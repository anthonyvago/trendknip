//! Starts, watches, and stops the Python backend.
//!
//! The protocol is described in `backend/trendknip/server.py`.

use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde::Serialize;
use tauri::{AppHandle, Emitter, Manager};

use crate::process_tree::{self, ProcessTree};

const READY_PREFIX: &str = "TRENDKNIP_READY ";
const STATUS_EVENT: &str = "backend-status";
/// Generous: the first start after an installation is slow because macOS and
/// Windows inspect every new file.
const START_TIMEOUT: Duration = Duration::from_secs(90);
const STOP_TIMEOUT: Duration = Duration::from_secs(6);

#[derive(Clone, Serialize)]
#[serde(tag = "state", rename_all = "camelCase")]
pub enum Status {
    Starting,
    #[serde(rename_all = "camelCase")]
    Ready {
        base_url: String,
        token: String,
    },
    #[serde(rename_all = "camelCase")]
    Failed {
        reason: String,
    },
    Stopped,
}

struct Running {
    child: Child,
    /// Closing this pipe tells the backend to stop.
    stdin: Option<ChildStdin>,
    tree: Option<ProcessTree>,
}

struct Inner {
    status: Status,
    running: Option<Running>,
    /// Goes up with every start, so a watcher of an earlier process cannot
    /// overwrite the status of the current one.
    generation: u64,
}

pub struct Backend(Mutex<Inner>);

impl Default for Backend {
    fn default() -> Self {
        Self(Mutex::new(Inner {
            status: Status::Stopped,
            running: None,
            generation: 0,
        }))
    }
}

struct Runtime {
    python: PathBuf,
    backend: PathBuf,
    ffmpeg: Option<PathBuf>,
}

impl Runtime {
    fn bundled(resources: &Path) -> Self {
        let python = if cfg!(windows) {
            "python/python.exe"
        } else {
            "python/bin/python3"
        };
        Self {
            python: resources.join(python),
            backend: resources.join("backend"),
            ffmpeg: Some(resources.join("ffmpeg")),
        }
    }

    /// The virtual environment of a source checkout.
    fn development() -> Self {
        let backend = Path::new(env!("CARGO_MANIFEST_DIR")).join("../backend");
        let python = if cfg!(windows) {
            ".venv/Scripts/python.exe"
        } else {
            ".venv/bin/python"
        };
        Self {
            python: backend.join(python),
            backend,
            ffmpeg: None,
        }
    }

    fn locate(app: &AppHandle) -> Result<Self, String> {
        let resources = app.path().resource_dir().map_err(|e| e.to_string())?;
        let bundled = Self::bundled(&resources.join("resources"));
        if bundled.python.exists() || !cfg!(debug_assertions) {
            return Ok(bundled);
        }
        Ok(Self::development())
    }

    fn command(&self) -> Command {
        let mut command = Command::new(&self.python);
        command
            .args(["-m", "trendknip.server"])
            .current_dir(&self.backend)
            // Settings of another Python installation must not leak in.
            .env_remove("PYTHONHOME")
            .env_remove("PYTHONPATH")
            .env("PYTHONNOUSERSITE", "1")
            .env("PYTHONUTF8", "1")
            // Files written next to the program would break the macOS signature
            // and stay behind after uninstalling on Windows.
            .env("PYTHONDONTWRITEBYTECODE", "1")
            // The backend sets this itself as well (trendknip/privacy.py). ONNX Runtime
            // reports to Microsoft without it.
            .env("ORT_DISABLE_TELEMETRY", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        if let Some(ffmpeg) = &self.ffmpeg {
            command.env("TRENDKNIP_FFMPEG_DIR", ffmpeg);
        }
        process_tree::prepare(&mut command);
        command
    }
}

fn new_token() -> Result<String, String> {
    let mut bytes = [0u8; 32];
    getrandom::fill(&mut bytes).map_err(|e| e.to_string())?;
    Ok(bytes.iter().map(|b| format!("{b:02x}")).collect())
}

fn parse_ready(line: &str) -> Option<u16> {
    let payload: serde_json::Value = serde_json::from_str(line.strip_prefix(READY_PREFIX)?).ok()?;
    payload["port"].as_u64()?.try_into().ok()
}

impl Backend {
    pub fn status(&self) -> Status {
        self.0.lock().unwrap().status.clone()
    }

    fn set_status(&self, app: &AppHandle, generation: u64, status: Status) {
        let mut inner = self.0.lock().unwrap();
        if inner.generation != generation {
            return;
        }
        inner.status = status.clone();
        drop(inner);
        let _ = app.emit(STATUS_EVENT, status);
    }

    pub fn start(&self, app: &AppHandle) {
        self.stop();
        let generation = {
            let mut inner = self.0.lock().unwrap();
            inner.generation += 1;
            inner.generation
        };
        self.set_status(app, generation, Status::Starting);
        if let Err(reason) = self.spawn(app, generation) {
            log::error!("Backend did not start: {reason}");
            self.set_status(app, generation, Status::Failed { reason });
        }
    }

    fn spawn(&self, app: &AppHandle, generation: u64) -> Result<(), String> {
        let runtime = Runtime::locate(app)?;
        let token = new_token()?;
        let mut child = runtime
            .command()
            .spawn()
            .map_err(|e| format!("{}: {e}", runtime.python.display()))?;

        // Without the job object a crash of the app could leave children behind,
        // but the backend itself still stops when its stdin closes.
        let tree = ProcessTree::attach(&child)
            .inspect_err(|e| log::warn!("No process tree: {e}"))
            .ok();
        let mut stdin = child.stdin.take().ok_or("no stdin")?;
        let stdout = child.stdout.take().ok_or("no stdout")?;
        writeln!(stdin, "{}", serde_json::json!({ "token": token })).map_err(|e| e.to_string())?;

        self.0.lock().unwrap().running = Some(Running {
            child,
            stdin: Some(stdin),
            tree,
        });

        let timeout_app = app.clone();
        std::thread::spawn(move || {
            std::thread::sleep(START_TIMEOUT);
            let backend = timeout_app.state::<Backend>();
            if matches!(backend.status(), Status::Starting) {
                let reason = "timeout".to_string();
                backend.set_status(&timeout_app, generation, Status::Failed { reason });
            }
        });

        let app = app.clone();
        std::thread::spawn(move || {
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                if let Some(port) = parse_ready(&line) {
                    let status = Status::Ready {
                        base_url: format!("http://127.0.0.1:{port}"),
                        token: token.clone(),
                    };
                    app.state::<Backend>().set_status(&app, generation, status);
                }
            }
            // The pipe closes when the process ends. After a normal stop the
            // generation has moved on and this has no effect.
            let reason = "exited".to_string();
            app.state::<Backend>()
                .set_status(&app, generation, Status::Failed { reason });
        });
        Ok(())
    }

    /// Ask the backend to stop, and end the whole process tree if it does not.
    pub fn stop(&self) {
        let running = {
            let mut inner = self.0.lock().unwrap();
            inner.generation += 1;
            inner.status = Status::Stopped;
            inner.running.take()
        };
        let Some(mut running) = running else { return };

        drop(running.stdin.take());
        let deadline = Instant::now() + STOP_TIMEOUT;
        while Instant::now() < deadline {
            if matches!(running.child.try_wait(), Ok(Some(_))) {
                break;
            }
            std::thread::sleep(Duration::from_millis(50));
        }
        // Also after a clean exit: a child of the backend may still be running.
        if let Some(tree) = &running.tree {
            tree.kill();
        }
        let _ = running.child.kill();
        let _ = running.child.wait();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_port_from_the_ready_line() {
        assert_eq!(
            parse_ready("TRENDKNIP_READY {\"port\": 51234}"),
            Some(51234)
        );
    }

    #[test]
    fn ignores_other_output() {
        assert_eq!(parse_ready("INFO starting"), None);
        assert_eq!(parse_ready("TRENDKNIP_READY nonsense"), None);
        assert_eq!(parse_ready("TRENDKNIP_READY {\"port\": 99999}"), None);
    }

    #[test]
    fn tokens_are_long_and_unique() {
        let (first, second) = (new_token().unwrap(), new_token().unwrap());
        assert_eq!(first.len(), 64);
        assert_ne!(first, second);
    }
}
