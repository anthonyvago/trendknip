//! App updates (SPECIFICATION.md, chapter 11).
//!
//! The address and the public key are fixed at build time. A build without them,
//! such as a local one, reports that updates are not set up. The plugin verifies
//! the signature of every download before anything is installed.

use std::sync::Mutex;

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager, State};
use tauri_plugin_updater::{Update, UpdaterExt};

use crate::backend::Backend;

const PROGRESS_EVENT: &str = "update-progress";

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
            "check_failed".to_string()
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
pub async fn update_download(app: AppHandle, pending: State<'_, Pending>) -> Result<(), Code> {
    let update = match &*pending.0.lock().unwrap() {
        Some((_, Some(_))) => return Ok(()),
        Some((update, None)) => update.clone(),
        None => return Err("nothing_to_install".into()),
    };
    let mut received = 0;
    let bytes = update
        .download(
            |chunk, total| {
                received += chunk as u64;
                let _ = app.emit(PROGRESS_EVENT, Progress { received, total });
            },
            || {},
        )
        .await
        .map_err(|e| {
            log::error!("Update download failed: {e}");
            match e {
                tauri_plugin_updater::Error::Minisign(_)
                | tauri_plugin_updater::Error::Base64(_)
                | tauri_plugin_updater::Error::SignatureUtf8(_)
                | tauri_plugin_updater::Error::SignedVersionMismatch { .. }
                | tauri_plugin_updater::Error::MissingSignedVersion => "bad_signature",
                _ => "download_failed",
            }
        })?;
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
        return Err("install_failed".into());
    }
    app.restart();
}
