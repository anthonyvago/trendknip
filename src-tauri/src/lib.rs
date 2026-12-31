//! The desktop shell: the window, the system tray, the backend process, and app updates.

mod backend;
mod process_tree;
mod tray;
mod updates;

use backend::{Backend, Status};
use tauri::webview::NewWindowResponse;
use tauri::{AppHandle, Manager, RunEvent, State, Url, WebviewWindowBuilder};

#[tauri::command]
fn backend_status(backend: State<'_, Backend>) -> Status {
    backend.status()
}

/// Stopping can take a few seconds, so this must not run on the main thread.
#[tauri::command(async)]
fn backend_restart(app: AppHandle, backend: State<'_, Backend>) {
    backend.start(&app);
}

fn is_youtube(url: &Url) -> bool {
    url.scheme() == "https" && url.host_str() == Some("www.youtube.com") && url.port().is_none()
}

/// The window from tauri.conf.json. Links in the YouTube player ask for a new window;
/// those open in the browser of the user, and nothing else does.
fn create_main_window(app: &AppHandle) -> tauri::Result<()> {
    let config = &app.config().app.windows[0];
    WebviewWindowBuilder::from_config(app, config)?
        .on_new_window(|url, _features| {
            if is_youtube(&url) {
                if let Err(error) = tauri_plugin_opener::open_url(&url, None::<&str>) {
                    log::warn!("The browser did not open: {error}");
                }
            }
            NewWindowResponse::Deny
        })
        .build()?;
    Ok(())
}

fn show_main_window(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.unminimize();
        let _ = window.show();
        let _ = window.set_focus();
    }
}

pub fn run() {
    tauri::Builder::default()
        // Must come first: a second start only brings the first window forward.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            show_main_window(app);
        }))
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .manage(Backend::default())
        .manage(updates::Pending::default())
        .manage(tray::BackgroundMode::default())
        .on_window_event(tray::on_window_event)
        .invoke_handler(tauri::generate_handler![
            backend_status,
            backend_restart,
            tray::set_background_mode,
            updates::update_check,
            updates::update_download,
            updates::update_install,
        ])
        .setup(|app| {
            create_main_window(app.handle())?;
            let handle = app.handle().clone();
            // In the background, so the window is there at once.
            std::thread::spawn(move || handle.state::<Backend>().start(&handle));
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("the app could not start")
        .run(|app, event| match event {
            RunEvent::Exit => app.state::<Backend>().stop(),
            // A click on the icon in the Dock.
            #[cfg(target_os = "macos")]
            RunEvent::Reopen { .. } => show_main_window(app),
            _ => {}
        });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_youtube_opens_in_the_browser() {
        let allowed = |url: &str| is_youtube(&Url::parse(url).unwrap());
        assert!(allowed(
            "https://www.youtube.com/watch?v=aaaaaaaaaaa&feature=emb_logo"
        ));
        for url in [
            "http://www.youtube.com/watch?v=aaaaaaaaaaa",
            "https://www.youtube.com.evil.example/",
            "https://www.youtube.com@evil.example/",
            "https://www.youtube.com:8443/",
            "https://evil.example/https://www.youtube.com/",
            "file:///etc/passwd",
            "about:blank",
        ] {
            assert!(!allowed(url), "{url}");
        }
    }
}
