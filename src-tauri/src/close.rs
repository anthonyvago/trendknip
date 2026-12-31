//! Closing the app (SPECIFICATION.md, 5.5).
//!
//! The interface decides, because it can ask the backend what is running and ask the user
//! what to do. It gets a few seconds to react. After that the app closes anyway, so a
//! broken interface can never keep it open.

use std::sync::Mutex;
use std::time::Duration;

use serde::Deserialize;
use tauri::{AppHandle, Emitter, Manager, State, Window, WindowEvent};

use crate::backend::{Backend, Status};
use crate::show_main_window;
use crate::tray::{self, Labels};

const REQUEST_EVENT: &str = "close-requested";
const ANSWER_TIMEOUT: Duration = Duration::from_secs(5);

/// The question to the interface that is still open.
#[derive(Default)]
pub struct Question(Mutex<Asked>);

#[derive(Default)]
struct Asked {
    number: u64,
    answered: bool,
}

impl Question {
    fn ask(&self) -> u64 {
        let mut asked = self.0.lock().unwrap();
        *asked = Asked {
            number: asked.number + 1,
            answered: false,
        };
        asked.number
    }

    fn answer(&self) {
        self.0.lock().unwrap().answered = true;
    }

    /// Not when there is a newer question: that one has its own clock.
    fn is_ignored(&self, number: u64) -> bool {
        let asked = self.0.lock().unwrap();
        asked.number == number && !asked.answered
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Step {
    Hide,
    Ask,
    Exit,
}

/// Without a backend nothing is running, and the interface could not find out either.
fn next_step(closes_window: bool, in_background: bool, backend_ready: bool) -> Step {
    match (closes_window && in_background, backend_ready) {
        (true, _) => Step::Hide,
        (false, true) => Step::Ask,
        (false, false) => Step::Exit,
    }
}

pub fn on_window_event(window: &Window, event: &WindowEvent) {
    if let WindowEvent::CloseRequested { api, .. } = event {
        api.prevent_close();
        request(window.app_handle(), true);
    }
}

/// The user wants to quit, from the tray or with Cmd+Q.
pub fn quit(app: &AppHandle) {
    request(app, false);
}

fn request(app: &AppHandle, closes_window: bool) {
    let ready = matches!(app.state::<Backend>().status(), Status::Ready { .. });
    match next_step(closes_window, tray::is_on(app), ready) {
        Step::Hide => hide(app),
        Step::Exit => app.exit(0),
        Step::Ask => ask(app),
    }
}

fn ask(app: &AppHandle) {
    let number = app.state::<Question>().ask();
    let _ = app.emit(REQUEST_EVENT, ());
    let app = app.clone();
    std::thread::spawn(move || {
        std::thread::sleep(ANSWER_TIMEOUT);
        if app.state::<Question>().is_ignored(number) {
            log::warn!("The interface did not react to closing. The app closes anyway.");
            app.exit(0);
        }
    });
}

fn hide(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.hide();
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Answer {
    /// Something is running, so the user gets to choose.
    Asking,
    Close,
    /// Go on without the window.
    Background,
    /// The work that kept the app open in the background is done.
    Finished,
}

#[tauri::command]
pub fn close_answer(
    app: AppHandle,
    question: State<'_, Question>,
    answer: Answer,
    labels: Labels,
) -> Result<(), String> {
    question.answer();
    match answer {
        // The window can be hidden when this comes from the tray.
        Answer::Asking => show_main_window(&app),
        Answer::Close => app.exit(0),
        Answer::Background => {
            tray::turn_on_until_shown(&app, labels)?;
            hide(&app);
        }
        Answer::Finished => {
            if tray::is_on_until_shown(&app) {
                app.exit(0);
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hides_asks_or_closes() {
        for ready in [true, false] {
            assert_eq!(next_step(true, true, ready), Step::Hide);
        }
        assert_eq!(next_step(true, false, true), Step::Ask);
        assert_eq!(next_step(false, true, true), Step::Ask);
        assert_eq!(next_step(false, false, true), Step::Ask);
        assert_eq!(next_step(true, false, false), Step::Exit);
        assert_eq!(next_step(false, true, false), Step::Exit);
    }

    #[test]
    fn only_a_question_without_an_answer_closes_the_app() {
        let question = Question::default();
        let first = question.ask();
        assert!(question.is_ignored(first));
        question.answer();
        assert!(!question.is_ignored(first));

        // Closing again starts over, also when the interface has stopped since.
        let second = question.ask();
        assert!(!question.is_ignored(first));
        assert!(question.is_ignored(second));
    }
}
