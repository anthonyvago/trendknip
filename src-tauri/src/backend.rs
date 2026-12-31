//! Starts, watches, and stops the Python backend.
//!
//! The protocol is described in `backend/trendknip/server.py`.

use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager};

use crate::process_tree::{self, ProcessTree};
use crate::tray;

const READY_PREFIX: &str = "TRENDKNIP_READY ";
const REFUSED_PREFIX: &str = "TRENDKNIP_REFUSED ";
const STATUS_EVENT: &str = "backend-status";
/// Generous: the first start after an installation is slow because macOS and
/// Windows inspect every new file.
const START_TIMEOUT: Duration = Duration::from_secs(90);
const STOP_TIMEOUT: Duration = Duration::from_secs(6);
/// How long to wait before each automatic restart. After these the user decides.
const RESTART_PAUSES: [Duration; 2] = [Duration::from_secs(2), Duration::from_secs(10)];
/// A backend that ran this long was fine, so the count of restarts starts again.
const STABLE_AFTER: Duration = Duration::from_secs(5 * 60);

#[derive(Clone, Serialize)]
#[serde(tag = "state", rename_all = "camelCase")]
pub enum Status {
    Starting,
    #[serde(rename_all = "camelCase")]
    Ready {
        base_url: String,
        token: String,
    },
    Failed(Failure),
    Stopped,
}

/// Why the backend does not run. The interface has a text for the known reasons.
#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
pub struct Failure {
    reason: String,
    /// A copy of the data that this version can still read, with `newer_data`.
    backup: Option<String>,
}

impl Failure {
    fn new(reason: impl Into<String>) -> Self {
        Self {
            reason: reason.into(),
            backup: None,
        }
    }
}

struct Running {
    child: Child,
    /// Closing this pipe tells the backend to stop.
    stdin: Option<ChildStdin>,
    tree: Option<ProcessTree>,
}

/// Counts automatic restarts, so a backend that keeps crashing is not started forever.
#[derive(Default)]
struct Restarts {
    done: usize,
    ready_at: Option<Instant>,
}

impl Restarts {
    /// The pause before the next restart, or None when it was tried often enough.
    fn next(&mut self, now: Instant) -> Option<Duration> {
        if let Some(ready_at) = self.ready_at.take() {
            if now.duration_since(ready_at) >= STABLE_AFTER {
                self.done = 0;
            }
        }
        let pause = RESTART_PAUSES.get(self.done).copied();
        self.done += 1;
        pause
    }
}

struct Inner {
    status: Status,
    running: Option<Running>,
    restarts: Restarts,
    /// Goes up with every start, so a watcher of an earlier process cannot
    /// overwrite the status of the current one.
    generation: u64,
}

pub struct Backend {
    inner: Mutex<Inner>,
    /// Held while a process is started or stopped, so only one of those happens at a time.
    switching: Mutex<()>,
}

impl Default for Backend {
    fn default() -> Self {
        Self {
            inner: Mutex::new(Inner {
                status: Status::Stopped,
                running: None,
                restarts: Restarts::default(),
                generation: 0,
            }),
            switching: Mutex::new(()),
        }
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
        let bundled = Self::bundled(&plain_path(resources).join("resources"));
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

fn parse_refused(line: &str) -> Option<Failure> {
    serde_json::from_str(line.strip_prefix(REFUSED_PREFIX)?).ok()
}

/// Tauri gives paths on Windows as `\\?\C:\...`. Python would pass that spelling on to
/// FFmpeg and Deno, and then the installer does not recognise their processes
/// (windows/hooks.nsh). Every path in the installation is short enough without it.
fn plain_path(path: PathBuf) -> PathBuf {
    let plain = path
        .to_str()
        .and_then(|text| text.strip_prefix(r"\\?\"))
        .filter(|text| text.as_bytes().get(1..3) == Some(br":\"))
        .map(PathBuf::from);
    plain.unwrap_or(path)
}

impl Backend {
    pub fn status(&self) -> Status {
        self.inner.lock().unwrap().status.clone()
    }

    fn set_status(&self, app: &AppHandle, generation: u64, status: Status) {
        let mut inner = self.inner.lock().unwrap();
        if inner.generation != generation {
            return;
        }
        if matches!(status, Status::Ready { .. }) {
            inner.restarts.ready_at = Some(Instant::now());
        }
        inner.status = status.clone();
        drop(inner);
        let failed = matches!(status, Status::Failed(_));
        let _ = app.emit(STATUS_EVENT, status);
        tray::update(app);
        if failed {
            tray::show_failure(app);
        }
    }

    /// Start the backend, or replace the one that is there.
    pub fn start(&self, app: &AppHandle) {
        let _switching = self.switching.lock().unwrap();
        // A second click while the first one is still at work changes nothing.
        if matches!(self.status(), Status::Starting) {
            return;
        }
        self.inner.lock().unwrap().restarts = Restarts::default();
        self.launch(app);
    }

    /// Only call this while holding `switching`.
    fn launch(&self, app: &AppHandle) {
        let (generation, old) = self.next_generation();
        self.set_status(app, generation, Status::Starting);
        if let Some(old) = old {
            old.end();
        }
        if let Err(reason) = self.spawn(app, generation) {
            log::error!("Backend did not start: {reason}");
            self.set_status(app, generation, Status::Failed(Failure::new(reason)));
        }
    }

    /// Take over from the current process. From here on its messages have no effect.
    fn next_generation(&self) -> (u64, Option<Running>) {
        let mut inner = self.inner.lock().unwrap();
        inner.generation += 1;
        (inner.generation, inner.running.take())
    }

    /// The backend says it cannot work with this data. A restart would not change that.
    fn refused(&self, app: &AppHandle, generation: u64, failure: Failure) {
        let _switching = self.switching.lock().unwrap();
        if self.inner.lock().unwrap().generation != generation {
            return; // stopped or replaced on purpose
        }
        log::error!("The backend refused to start: {}", failure.reason);
        let (generation, old) = self.next_generation();
        self.set_status(app, generation, Status::Failed(failure));
        if let Some(old) = old {
            old.end();
        }
    }

    /// The process of this generation ended by itself: try again a few times.
    fn exited(&self, app: &AppHandle, generation: u64) {
        let switching = self.switching.lock().unwrap();
        if self.inner.lock().unwrap().generation != generation {
            return; // stopped or replaced on purpose
        }
        let (generation, old) = self.next_generation();
        if let Some(old) = old {
            old.end();
        }
        let pause = self.inner.lock().unwrap().restarts.next(Instant::now());
        let Some(pause) = pause else {
            self.set_status(app, generation, Status::Failed(Failure::new("exited")));
            return;
        };
        log::warn!("The backend stopped by itself. Starting it again in {pause:?}.");
        self.set_status(app, generation, Status::Starting);
        drop(switching);

        std::thread::sleep(pause);
        let _switching = self.switching.lock().unwrap();
        if self.inner.lock().unwrap().generation == generation {
            self.launch(app);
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

        self.inner.lock().unwrap().running = Some(Running {
            child,
            stdin: Some(stdin),
            tree,
        });

        let timeout_app = app.clone();
        std::thread::spawn(move || {
            std::thread::sleep(START_TIMEOUT);
            let backend = timeout_app.state::<Backend>();
            if matches!(backend.status(), Status::Starting) {
                let failure = Failure::new("timeout");
                backend.set_status(&timeout_app, generation, Status::Failed(failure));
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
                } else if let Some(failure) = parse_refused(&line) {
                    app.state::<Backend>().refused(&app, generation, failure);
                }
            }
            // The pipe closes when the process ends.
            app.state::<Backend>().exited(&app, generation);
        });
        Ok(())
    }

    pub fn stop(&self) {
        let _switching = self.switching.lock().unwrap();
        let (_, running) = self.next_generation();
        self.inner.lock().unwrap().status = Status::Stopped;
        if let Some(running) = running {
            running.end();
        }
    }
}

impl Running {
    /// Ask the backend to stop, and end the whole process tree if it does not.
    fn end(mut self) {
        drop(self.stdin.take());
        let deadline = Instant::now() + STOP_TIMEOUT;
        while Instant::now() < deadline {
            if matches!(self.child.try_wait(), Ok(Some(_))) {
                break;
            }
            std::thread::sleep(Duration::from_millis(50));
        }
        // Also after a clean exit: a child of the backend may still be running.
        if let Some(tree) = &self.tree {
            tree.kill();
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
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
    fn reads_why_the_backend_refuses() {
        assert_eq!(
            parse_refused(r#"TRENDKNIP_REFUSED {"reason": "newer_data", "backup": "/b.db"}"#),
            Some(Failure {
                reason: "newer_data".into(),
                backup: Some("/b.db".into())
            })
        );
        let without_backup = r#"TRENDKNIP_REFUSED {"reason": "newer_data", "backup": null}"#;
        assert_eq!(
            parse_refused(without_backup),
            Some(Failure::new("newer_data"))
        );
        assert_eq!(parse_refused("TRENDKNIP_READY {\"port\": 51234}"), None);
    }

    #[test]
    fn the_interface_gets_the_reason_and_the_backup() {
        let status = Status::Failed(Failure::new("exited"));
        assert_eq!(
            serde_json::to_value(status).unwrap(),
            serde_json::json!({ "state": "failed", "reason": "exited", "backup": null })
        );
    }

    #[test]
    fn paths_lose_the_windows_prefix() {
        let plain = |path: &str| plain_path(path.into()).to_str().unwrap().to_string();
        assert_eq!(plain(r"\\?\C:\Users\Zoë\AppData"), r"C:\Users\Zoë\AppData");
        for path in [
            r"C:\Users",
            r"\\?\UNC\server\share",
            r"\\server\share",
            "/usr/lib",
        ] {
            assert_eq!(plain(path), path);
        }
    }

    #[test]
    fn restarts_twice_and_then_leaves_it_to_the_user() {
        let (mut restarts, now) = (Restarts::default(), Instant::now());
        restarts.ready_at = Some(now);
        assert_eq!(restarts.next(now), Some(RESTART_PAUSES[0]));
        assert_eq!(restarts.next(now), Some(RESTART_PAUSES[1]));
        restarts.ready_at = Some(now);
        assert_eq!(restarts.next(now + STABLE_AFTER / 2), None);
        assert_eq!(restarts.next(now + STABLE_AFTER * 2), None);
    }

    #[test]
    fn a_backend_that_ran_well_gets_new_chances() {
        let (mut restarts, now) = (Restarts::default(), Instant::now());
        restarts.next(now);
        restarts.next(now);
        restarts.ready_at = Some(now);
        assert_eq!(restarts.next(now + STABLE_AFTER), Some(RESTART_PAUSES[0]));
    }

    #[test]
    fn tokens_are_long_and_unique() {
        let (first, second) = (new_token().unwrap(), new_token().unwrap());
        assert_eq!(first.len(), 64);
        assert_ne!(first, second);
    }
}
