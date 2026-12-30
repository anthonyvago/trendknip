//! Background mode: with it on, closing the window leaves the app running in the
//! system tray, so the feed stays up to date (SPECIFICATION.md, 6.3).

use std::sync::atomic::{AtomicBool, Ordering};

use serde::Deserialize;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager, State, Window, WindowEvent, Wry};

use crate::show_main_window;

const TRAY: &str = "main";
const OPEN: &str = "open";
const QUIT: &str = "quit";

/// Whether closing the window hides it. Only on while there is a tray icon,
/// because without one nobody could open or quit the hidden app.
#[derive(Default)]
pub struct BackgroundMode(AtomicBool);

/// Texts of the menu, in the language of the interface.
#[derive(Deserialize)]
pub struct Labels {
    open: String,
    quit: String,
}

#[tauri::command]
pub fn set_background_mode(
    app: AppHandle,
    mode: State<'_, BackgroundMode>,
    enabled: bool,
    labels: Labels,
) -> Result<(), String> {
    if enabled {
        let shown = show_icon(&app, &labels).map_err(|e| e.to_string());
        mode.0.store(shown.is_ok(), Ordering::Relaxed);
        shown
    } else {
        mode.0.store(false, Ordering::Relaxed);
        app.remove_tray_by_id(TRAY);
        Ok(())
    }
}

fn show_icon(app: &AppHandle, labels: &Labels) -> tauri::Result<()> {
    let menu = menu(app, labels)?;
    if let Some(tray) = app.tray_by_id(TRAY) {
        return tray.set_menu(Some(menu));
    }
    let mut tray = TrayIconBuilder::with_id(TRAY)
        .tooltip("TrendKnip")
        .menu(&menu)
        // On Windows a click opens the app and a right-click opens the menu.
        .show_menu_on_left_click(!cfg!(windows))
        .on_menu_event(|app, event| match event.id().as_ref() {
            OPEN => show_main_window(app),
            QUIT => app.exit(0),
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                if cfg!(windows) {
                    show_main_window(tray.app_handle());
                }
            }
        });
    if let Some(icon) = app.default_window_icon() {
        tray = tray.icon(icon.clone());
    }
    tray.build(app)?;
    Ok(())
}

fn menu(app: &AppHandle, labels: &Labels) -> tauri::Result<Menu<Wry>> {
    let open = MenuItem::with_id(app, OPEN, &labels.open, true, None::<&str>)?;
    let quit = MenuItem::with_id(app, QUIT, &labels.quit, true, None::<&str>)?;
    Menu::with_items(app, &[&open, &quit])
}

pub fn on_window_event(window: &Window, event: &WindowEvent) {
    if let WindowEvent::CloseRequested { api, .. } = event {
        if window.state::<BackgroundMode>().0.load(Ordering::Relaxed) {
            api.prevent_close();
            let _ = window.hide();
        }
    }
}
