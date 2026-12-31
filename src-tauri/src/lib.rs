//! The desktop shell: the window, the system tray, the backend process, and app updates.

mod backend;
mod close;
#[cfg(target_os = "macos")]
mod menu;
mod process_tree;
mod tray;
#[cfg(feature = "update-test")]
mod update_test;
mod updates;

use backend::{Backend, Status};
use tauri::webview::{NewWindowResponse, PermissionKind, PermissionResponse};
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

/// The calendar page of a Postiz server. The user can have a server of their own, so its
/// address cannot be on the list in capabilities/main.json; the page always is the same.
fn postiz_calendar(address: &str) -> Option<Url> {
    let mut url = Url::parse(address).ok()?;
    if !matches!(url.scheme(), "http" | "https")
        || !url.has_host()
        || !url.username().is_empty()
        || url.password().is_some()
    {
        return None;
    }
    url.set_path("/launches");
    url.set_query(None);
    url.set_fragment(None);
    Some(url)
}

#[tauri::command]
fn open_postiz(address: String) -> Result<(), String> {
    let url = postiz_calendar(&address).ok_or("bad_address")?;
    tauri_plugin_opener::open_url(url, None::<&str>).map_err(|e| e.to_string())
}

fn is_youtube(url: &Url) -> bool {
    url.scheme() == "https" && url.host_str() == Some("www.youtube.com") && url.port().is_none()
}

/// The page of the interface: built into the app, or from Vite during development.
fn is_interface(url: &Url, dev_server: Option<&Url>) -> bool {
    match dev_server {
        Some(server) => url.origin() == server.origin(),
        None if cfg!(windows) => {
            url.scheme() == "http" && url.host_str() == Some("tauri.localhost")
        }
        None => url.scheme() == "tauri" && url.host_str() == Some("localhost"),
    }
}

/// The two pages around the YouTube player, see backend/trendknip/discover/embed.py.
fn is_player_frame(url: &Url) -> bool {
    match (url.scheme(), url.host_str()) {
        ("http", Some("127.0.0.1")) => url.path().starts_with("/media/embed/"),
        ("https", Some("www.youtube-nocookie.com")) => url.path().starts_with("/embed/"),
        ("about", _) => true, // empty frames the player makes for itself
        _ => false,
    }
}

/// Windows only asks for the window itself. macOS and Linux also ask for the frames in
/// it, without telling them apart, so there the frames of the player have to pass.
fn may_navigate(url: &Url, dev_server: Option<&Url>) -> bool {
    is_interface(url, dev_server) || (!cfg!(windows) && is_player_frame(url))
}

/// What a page may use of the computer. The user can record their own voice for a clip, and
/// macOS and Windows still ask the user themselves or follow the privacy settings there.
/// The player of YouTube cannot: its frames are not given the microphone.
fn permission(kind: PermissionKind) -> PermissionResponse {
    match kind {
        PermissionKind::Microphone => PermissionResponse::Allow,
        PermissionKind::Camera
        | PermissionKind::DisplayCapture
        | PermissionKind::Geolocation
        | PermissionKind::Notifications => PermissionResponse::Deny,
        _ => PermissionResponse::Default,
    }
}

/// The window from tauri.conf.json. Nothing can replace the interface in it. Links in the
/// YouTube player ask for a new window; those open in the browser of the user, and
/// nothing else does.
fn create_main_window(app: &AppHandle) -> tauri::Result<()> {
    let config = app.config();
    let dev_server = config.build.dev_url.clone().filter(|_| tauri::is_dev());
    WebviewWindowBuilder::from_config(app, &config.app.windows[0])?
        .on_navigation(move |url| may_navigate(url, dev_server.as_ref()))
        .on_permission_request(|_webview, kind| permission(kind))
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
        tray::window_shown(app);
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
        .manage(updates::Download::default())
        .manage(tray::BackgroundMode::default())
        .manage(close::Question::default())
        .on_window_event(close::on_window_event)
        .invoke_handler(tauri::generate_handler![
            backend_status,
            backend_restart,
            tray::set_background_mode,
            close::close_answer,
            open_postiz,
            updates::update_check,
            updates::update_download,
            updates::update_cancel,
            updates::update_install,
        ])
        .setup(|app| {
            #[cfg(target_os = "macos")]
            menu::set(app.handle())?;
            create_main_window(app.handle())?;
            #[cfg(feature = "update-test")]
            update_test::start(app.handle());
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
    fn only_the_interface_and_the_player_load_in_the_window() {
        let allowed = |url: &str| may_navigate(&Url::parse(url).unwrap(), None);
        let interface = if cfg!(windows) {
            "http://tauri.localhost/#/discover"
        } else {
            "tauri://localhost/#/discover"
        };
        assert!(allowed(interface));
        for url in [
            "http://127.0.0.1:50123/media/embed/aaaaaaaaaaa?signature=x",
            "https://www.youtube-nocookie.com/embed/aaaaaaaaaaa?rel=0",
            "about:blank",
        ] {
            assert_eq!(allowed(url), !cfg!(windows), "{url}");
        }
        for url in [
            "https://www.youtube.com/watch?v=aaaaaaaaaaa",
            "https://www.youtube-nocookie.com/channel/aaaaaaaaaaa",
            "http://www.youtube-nocookie.com/embed/aaaaaaaaaaa",
            "https://www.youtube-nocookie.com.evil.example/embed/aaaaaaaaaaa",
            "http://127.0.0.1:50123/api/projects",
            "http://127.0.0.1:1420/",
            "tauri://evil.example/",
            "http://tauri.localhost.evil.example/",
            "file:///etc/passwd",
            "data:text/html,hello",
        ] {
            assert!(!allowed(url), "{url}");
        }
    }

    #[test]
    fn the_development_server_is_the_interface_during_development() {
        let server = Url::parse("http://127.0.0.1:1420").unwrap();
        let allowed = |url: &str| may_navigate(&Url::parse(url).unwrap(), Some(&server));
        assert!(allowed("http://127.0.0.1:1420/#/projects"));
        assert!(!allowed("http://127.0.0.1:1421/"));
        assert!(!allowed("tauri://localhost/"));
    }

    #[test]
    fn opens_only_the_calendar_of_a_postiz_server() {
        let opened = |address: &str| postiz_calendar(address).map(|url| url.to_string());
        assert_eq!(
            opened("http://192.168.1.20:4007/launches").as_deref(),
            Some("http://192.168.1.20:4007/launches")
        );
        assert_eq!(
            opened("https://postiz.example.com/other?a=b#c").as_deref(),
            Some("https://postiz.example.com/launches")
        );
        for address in [
            "file:///etc/passwd",
            "https://u:p@example.com/",
            "launches",
            "ms-settings:x",
        ] {
            assert_eq!(opened(address), None, "{address}");
        }
    }

    #[test]
    fn a_page_only_gets_the_microphone() {
        assert_eq!(
            permission(PermissionKind::Microphone),
            PermissionResponse::Allow
        );
        for kind in [
            PermissionKind::Camera,
            PermissionKind::DisplayCapture,
            PermissionKind::Geolocation,
            PermissionKind::Notifications,
        ] {
            assert_eq!(permission(kind), PermissionResponse::Deny, "{kind:?}");
        }
    }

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
