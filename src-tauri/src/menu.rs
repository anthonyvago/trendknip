//! The menu bar on macOS: the standard one, but Quit asks first (SPECIFICATION.md, 5.5).
//!
//! The standard Quit ends the app without telling it.

use tauri::menu::{Menu, MenuItem};
use tauri::AppHandle;

use crate::close;

const QUIT: &str = "quit-app";

pub fn set(app: &AppHandle) -> tauri::Result<()> {
    let menu = Menu::default(app)?;
    let items = menu.items()?;
    // The menu with the name of the app comes first, and Quit is its last item.
    if let Some(own) = items.first().and_then(|item| item.as_submenu()) {
        let last = own.items()?.len().saturating_sub(1);
        let text = own
            .remove_at(last)?
            .and_then(|item| item.as_predefined_menuitem()?.text().ok())
            .unwrap_or_else(|| "Quit TrendKnip".into());
        own.append(&MenuItem::with_id(app, QUIT, text, true, Some("Cmd+Q"))?)?;
    }
    app.set_menu(menu)?;
    app.on_menu_event(|app, event| {
        if event.id().as_ref() == QUIT {
            close::quit(app);
        }
    });
    Ok(())
}
