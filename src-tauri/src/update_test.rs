//! Remote control for scripts/update_test.py. Only compiled with the feature `update-test`,
//! because there is no other way to click in the window of an installed app on every system.
//!
//! The test puts `<name>.js` in a folder and gets the result back as `<name>.json`. The
//! folder is fixed, because the installer starts the new version without our settings.

use std::ffi::OsStr;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::Duration;

use tauri::{AppHandle, Manager};

/// The build scripts look for this text in the program, see check_program.
const NOTICE: &str = "This TrendKnip was built for scripts/test_update.sh and may not be released.";
/// In the home folder of the user. The same name as in update_test.py.
const FOLDER: &str = "trendknip-update-test";

/// Writes what the shell and the updater report to `shell.log`, to explain a failure.
struct FileLog(PathBuf);

impl log::Log for FileLog {
    fn enabled(&self, metadata: &log::Metadata) -> bool {
        ["trendknip", "tauri_plugin_updater"]
            .iter()
            .any(|name| metadata.target().starts_with(name))
    }

    fn log(&self, record: &log::Record) {
        if self.enabled(record.metadata()) {
            let file = OpenOptions::new().create(true).append(true).open(&self.0);
            if let Ok(mut file) = file {
                let _ = writeln!(file, "{} {}", record.level(), record.args());
            }
        }
    }

    fn flush(&self) {}
}

pub fn start(app: &AppHandle) {
    eprintln!("{NOTICE}");
    let Ok(folder) = app.path().home_dir().map(|home| home.join(FOLDER)) else {
        return;
    };
    if !folder.is_dir() {
        return;
    }
    if log::set_logger(Box::leak(Box::new(FileLog(folder.join("shell.log"))))).is_ok() {
        log::set_max_level(log::LevelFilter::Debug);
    }
    log::info!("Version {} started.", app.package_info().version);

    let app = app.clone();
    std::thread::spawn(move || loop {
        std::thread::sleep(Duration::from_millis(100));
        for entry in std::fs::read_dir(&folder).into_iter().flatten().flatten() {
            let script = entry.path();
            if script.extension() == Some(OsStr::new("js")) {
                run(&app, script);
            }
        }
    });
}

fn run(app: &AppHandle, script: PathBuf) {
    let (Some(window), Ok(code)) = (
        app.get_webview_window("main"),
        std::fs::read_to_string(&script),
    ) else {
        return;
    };
    // A virus scanner can hold the file. Running it now would run it again later.
    if std::fs::remove_file(&script).is_err() {
        return;
    }
    let answer = script.with_extension("json");
    let asked = window.eval_with_callback(code, move |result| {
        let answer = answer.clone();
        std::thread::spawn(move || write(&answer, &result));
    });
    if let Err(error) = asked {
        log::warn!("The window did not take a script: {error}");
    }
}

fn write(answer: &Path, result: &str) {
    let unfinished = answer.with_extension("tmp");
    for _ in 0..50 {
        if std::fs::write(&unfinished, result).is_ok()
            && std::fs::rename(&unfinished, answer).is_ok()
        {
            return;
        }
        std::thread::sleep(Duration::from_millis(100));
    }
    log::warn!("An answer could not be written.");
}
