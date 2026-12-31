//! Background mode: with it on, closing the window leaves the app running in the
//! system tray, so the feed stays up to date (SPECIFICATION.md, 6.3).

use std::sync::Mutex;

use serde::Deserialize;
use tauri::image::Image;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager, State, Wry};

use crate::backend::{Backend, Status};
use crate::{close, show_main_window};

const TRAY: &str = "main";
const OPEN: &str = "open";
const QUIT: &str = "quit";
const FAILED: &str = "failed";

/// The texts of the tray while background mode is on. Closing the window then hides
/// it. Only set while there is a tray icon, because without one nobody could open or
/// quit the hidden app.
#[derive(Default)]
pub struct BackgroundMode(Mutex<Mode>);

#[derive(Default)]
struct Mode {
    /// Present when the icon is.
    labels: Option<Labels>,
    /// The user wants to stay active in the background, always.
    always: bool,
    /// The user closed the app, and it only finishes some work.
    until_shown: bool,
}

pub fn is_on(app: &AppHandle) -> bool {
    app.state::<BackgroundMode>()
        .0
        .lock()
        .unwrap()
        .labels
        .is_some()
}

pub fn is_on_until_shown(app: &AppHandle) -> bool {
    app.state::<BackgroundMode>().0.lock().unwrap().until_shown
}

/// Texts of the menu, in the language of the interface.
#[derive(Clone, Deserialize)]
pub struct Labels {
    open: String,
    quit: String,
    /// Shown when the backend has stopped and does not start again.
    failed: Option<String>,
}

#[tauri::command]
pub fn set_background_mode(
    app: AppHandle,
    mode: State<'_, BackgroundMode>,
    enabled: bool,
    labels: Labels,
) -> Result<(), String> {
    if enabled {
        let icon = show_icon(&app).map_err(|e| e.to_string());
        *mode.0.lock().unwrap() = Mode {
            labels: icon.is_ok().then_some(labels),
            always: true,
            until_shown: false,
        };
        update(&app);
        icon
    } else {
        turn_off(&app);
        Ok(())
    }
}

fn turn_off(app: &AppHandle) {
    *app.state::<BackgroundMode>().0.lock().unwrap() = Mode::default();
    app.remove_tray_by_id(TRAY);
}

/// Background mode for the work that is running now. Fails when there is no tray.
pub fn turn_on_until_shown(app: &AppHandle, labels: Labels) -> Result<(), String> {
    if !is_on(app) {
        show_icon(app).map_err(|e| e.to_string())?;
    }
    {
        let mode = app.state::<BackgroundMode>();
        let mut mode = mode.0.lock().unwrap();
        mode.labels = Some(labels);
        mode.until_shown = true;
    }
    update(app);
    Ok(())
}

/// The window is back, so closing it asks again. Later, because this can be called by the
/// icon that goes away.
pub fn window_shown(app: &AppHandle) {
    let handle = app.clone();
    let _ = app.run_on_main_thread(move || {
        let always = {
            let mode = handle.state::<BackgroundMode>();
            let mut mode = mode.0.lock().unwrap();
            if !std::mem::take(&mut mode.until_shown) {
                return;
            }
            mode.always
        };
        if !always {
            turn_off(&handle);
        }
    });
}

/// The backend has stopped for good, so the work the app stayed open for never ends. The
/// window says what is wrong. Does not wait, like `update`.
pub fn show_failure(app: &AppHandle) {
    let handle = app.clone();
    let _ = app.run_on_main_thread(move || {
        if is_on_until_shown(&handle) {
            show_main_window(&handle);
        }
    });
}

fn show_icon(app: &AppHandle) -> tauri::Result<()> {
    if app.tray_by_id(TRAY).is_some() {
        return Ok(());
    }
    TrayIconBuilder::with_id(TRAY)
        // On Windows a click opens the app and a right-click opens the menu.
        .show_menu_on_left_click(!cfg!(windows))
        .on_menu_event(|app, event| match event.id().as_ref() {
            // The window has the message and the button to try again.
            OPEN | FAILED => show_main_window(app),
            QUIT => close::quit(app),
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
        })
        .build(app)?;
    Ok(())
}

/// Show the state of the backend, because the window with the message may be hidden.
/// Does not wait: the caller may hold a lock that the main thread needs.
pub fn update(app: &AppHandle) {
    let handle = app.clone();
    let _ = app.run_on_main_thread(move || {
        if let Err(error) = redraw(&handle) {
            log::warn!("The tray icon could not be updated: {error}");
        }
    });
}

fn redraw(app: &AppHandle) -> tauri::Result<()> {
    let labels = app
        .state::<BackgroundMode>()
        .0
        .lock()
        .unwrap()
        .labels
        .clone();
    let (Some(tray), Some(labels)) = (app.tray_by_id(TRAY), labels) else {
        return Ok(());
    };
    let failed = matches!(app.state::<Backend>().status(), Status::Failed { .. });
    let message = labels.failed.as_deref().filter(|_| failed);

    tray.set_menu(Some(menu(app, &labels, message)?))?;
    tray.set_tooltip(Some(message.unwrap_or("TrendKnip")))?;
    if let Some(icon) = app.default_window_icon() {
        tray.set_icon(Some(if failed { with_dot(icon) } else { icon.clone() }))?;
    }
    Ok(())
}

/// The icon with a red dot in the lower right corner.
fn with_dot(icon: &Image<'_>) -> Image<'static> {
    let (width, height) = (icon.width(), icon.height());
    let radius = width.min(height) / 4;
    let (center_x, center_y) = (width - radius, height - radius);
    let mut rgba = icon.rgba().to_vec();
    for (index, pixel) in rgba.as_chunks_mut::<4>().0.iter_mut().enumerate() {
        let (x, y) = (index as u32 % width, index as u32 / width);
        if x.abs_diff(center_x).pow(2) + y.abs_diff(center_y).pow(2) <= radius.pow(2) {
            *pixel = [0xE5, 0x48, 0x4D, 0xFF];
        }
    }
    Image::new_owned(rgba, width, height)
}

fn menu(app: &AppHandle, labels: &Labels, message: Option<&str>) -> tauri::Result<Menu<Wry>> {
    let menu = Menu::new(app)?;
    if let Some(message) = message {
        menu.append(&MenuItem::with_id(
            app,
            FAILED,
            message,
            true,
            None::<&str>,
        )?)?;
    }
    menu.append(&MenuItem::with_id(
        app,
        OPEN,
        &labels.open,
        true,
        None::<&str>,
    )?)?;
    menu.append(&MenuItem::with_id(
        app,
        QUIT,
        &labels.quit,
        true,
        None::<&str>,
    )?)?;
    Ok(menu)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_dot_is_in_the_lower_right_corner_and_keeps_the_size() {
        let icon = with_dot(&Image::new_owned(vec![0; 32 * 32 * 4], 32, 32));
        let alpha = |x: usize, y: usize| icon.rgba()[(y * 32 + x) * 4 + 3];
        assert_eq!((icon.width(), icon.height()), (32, 32));
        assert_eq!((alpha(24, 24), alpha(31, 24)), (255, 255));
        assert_eq!((alpha(0, 0), alpha(31, 0), alpha(12, 24)), (0, 0, 0));
    }
}
