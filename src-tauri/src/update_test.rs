//! Remote control for scripts/update_test.py. Only compiled with the feature `update-test`,
//! because macOS has no other way to click in the window of an app.
//!
//! The test puts `<name>.js` in a folder and gets the result back as `<name>.json`.

use std::ffi::OsStr;
use std::path::PathBuf;
use std::time::Duration;

use tauri::{AppHandle, Manager};

/// The build scripts look for this text in the program, see check_program.
const NOTICE: &str = "This TrendKnip was built for scripts/test_update.sh and may not be released.";

pub fn start(app: &AppHandle) {
    eprintln!("{NOTICE}");
    let Some(folder) = std::env::var_os("TRENDKNIP_UPDATE_TEST_FOLDER").map(PathBuf::from) else {
        return;
    };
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
    let _ = std::fs::remove_file(&script);
    let _ = window.eval_with_callback(code, move |result| {
        let unfinished = script.with_extension("tmp");
        if std::fs::write(&unfinished, result).is_ok() {
            let _ = std::fs::rename(&unfinished, script.with_extension("json"));
        }
    });
}
