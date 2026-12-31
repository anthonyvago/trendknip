//! App updates (SPECIFICATION.md, chapter 11).
//!
//! The address and the public key are fixed at build time. A build without them,
//! such as a local one, reports that updates are not set up. The plugin verifies
//! the signature of every download before anything is installed.

use std::io::ErrorKind;
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager, State};
use tauri_plugin_updater::{Error as UpdaterError, Update, UpdaterExt};

use crate::backend::Backend;

const PROGRESS_EVENT: &str = "update-progress";
/// A download comes in thousands of parts, and nobody can read that many numbers.
const PROGRESS_INTERVAL: Duration = Duration::from_millis(200);

/// `{channel}` in the address is replaced by `stable` or `beta`.
const URL_TEMPLATE: Option<&str> = option_env!("TRENDKNIP_UPDATE_URL");
const PUBLIC_KEY: Option<&str> = option_env!("TRENDKNIP_UPDATE_PUBKEY");

#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Channel {
    Stable,
    Beta,
}

impl Channel {
    fn as_str(self) -> &'static str {
        match self {
            Self::Stable => "stable",
            Self::Beta => "beta",
        }
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Available {
    version: String,
    notes: Option<String>,
    date: Option<String>,
}

#[derive(Clone, Serialize)]
struct Progress {
    received: u64,
    total: Option<u64>,
}

/// The update found last, and its verified bytes once downloaded.
#[derive(Default)]
pub struct Pending(Mutex<Option<(Update, Option<Vec<u8>>)>>);

/// Stops the download that is running, if there is one.
#[derive(Default)]
pub struct Download(Mutex<Option<Box<dyn Fn() + Send>>>);

impl Download {
    fn stop(&self) {
        if let Some(stop) = self.0.lock().unwrap().take() {
            stop();
        }
    }
}

/// Error codes the interface translates.
type Code = String;

fn endpoint(channel: Channel) -> Result<(tauri::Url, String), Code> {
    let template = non_empty(URL_TEMPLATE).ok_or("not_configured")?;
    let key = non_empty(PUBLIC_KEY).ok_or("not_configured")?;
    let url = template.replace("{channel}", channel.as_str());
    let url = tauri::Url::parse(&url).map_err(|e| e.to_string())?;
    Ok((url, key.to_string()))
}

fn non_empty(value: Option<&'static str>) -> Option<&'static str> {
    value.map(str::trim).filter(|v| !v.is_empty())
}

/// What went wrong, as far as the user can do something about it.
fn code(error: &UpdaterError, otherwise: &str) -> Code {
    match error {
        UpdaterError::Reqwest(_) => "offline",
        UpdaterError::Minisign(_)
        | UpdaterError::Base64(_)
        | UpdaterError::SignatureUtf8(_)
        | UpdaterError::SignedVersionMismatch { .. }
        | UpdaterError::MissingSignedVersion => "bad_signature",
        UpdaterError::Io(e) if e.kind() == ErrorKind::StorageFull => "disk_full",
        _ => otherwise,
    }
    .to_string()
}

#[tauri::command]
pub async fn update_check(
    app: AppHandle,
    pending: State<'_, Pending>,
    channel: Channel,
) -> Result<Option<Available>, Code> {
    let (url, key) = endpoint(channel)?;
    let update = app
        .updater_builder()
        .pubkey(key)
        .endpoints(vec![url])
        .map_err(|e| e.to_string())?
        .build()
        .map_err(|e| e.to_string())?
        .check()
        .await
        .map_err(|e| {
            log::warn!("Update check failed: {e}");
            code(&e, "check_failed")
        })?;

    let available = update.as_ref().map(|u| Available {
        version: u.version.clone(),
        notes: u.body.clone(),
        date: u.date.map(|d| d.to_string()),
    });
    *pending.0.lock().unwrap() = update.map(|u| (u, None));
    Ok(available)
}

/// Download the update and verify its signature. Nothing changes on disk yet.
#[tauri::command]
pub async fn update_download(
    app: AppHandle,
    pending: State<'_, Pending>,
    download: State<'_, Download>,
) -> Result<(), Code> {
    let update = match &*pending.0.lock().unwrap() {
        Some((_, Some(_))) => return Ok(()),
        Some((update, None)) => update.clone(),
        None => return Err("nothing_to_install".into()),
    };
    // In a task of its own, because only a task can be stopped halfway.
    let task = tauri::async_runtime::spawn(fetch(app, update.clone()));
    let handle = task.inner().abort_handle();
    download.stop();
    *download.0.lock().unwrap() = Some(Box::new(move || handle.abort()));
    let bytes = task.await.map_err(|_| "cancelled")??;

    let mut pending = pending.0.lock().unwrap();
    // Another channel can have found another version in the meantime.
    match &*pending {
        Some((current, _)) if current.version == update.version => {
            *pending = Some((update, Some(bytes)));
            Ok(())
        }
        _ => Err("nothing_to_install".into()),
    }
}

async fn fetch(app: AppHandle, update: Update) -> Result<Vec<u8>, Code> {
    let mut received = 0;
    let mut reported: Option<Instant> = None;
    let bytes = update.download(
        |chunk, total| {
            received += chunk as u64;
            let is_due = reported.is_none_or(|at| at.elapsed() >= PROGRESS_INTERVAL);
            if is_due || Some(received) == total {
                reported = Some(Instant::now());
                let _ = app.emit(PROGRESS_EVENT, Progress { received, total });
            }
        },
        || {},
    );
    bytes.await.map_err(|e| {
        log::error!("Update download failed: {e}");
        code(&e, "download_failed")
    })
}

/// Stop the download. What was received is thrown away.
#[tauri::command]
pub fn update_cancel(download: State<'_, Download>) {
    download.stop();
}

/// Install a downloaded update and restart. The interface only offers this when
/// no job is running.
#[tauri::command]
pub async fn update_install(app: AppHandle, pending: State<'_, Pending>) -> Result<(), Code> {
    let Some((update, Some(bytes))) = pending.0.lock().unwrap().take() else {
        return Err("nothing_to_install".into());
    };
    // The installer replaces the backend's files, so nothing may be using them.
    app.state::<Backend>().stop();
    if let Err(error) = update.install(&bytes) {
        log::error!("Update installation failed: {error}");
        app.state::<Backend>().start(&app);
        let code = code(&error, "install_failed");
        // Keep the download, so the user can try again.
        *pending.0.lock().unwrap() = Some((update, Some(bytes)));
        return Err(code);
    }
    app.restart();
}
