# Building installers

You build a macOS installer on a Mac and a Windows installer on Windows. GitHub Actions does both, so you do not need a Mac and a Windows PC yourself.

## Set up once

**This can wait.** The installers also build without these steps. The app then says that updates are not set up.

1. Create the key pair for updates on your own computer. Choose a password when asked for one.

   ```bash
   npx @tauri-apps/cli@2.13.1 signer generate -w ~/trendknip-updater.key
   ```

2. Keep `trendknip-updater.key` and the password in your password manager. Never put them in the repository or in a chat. **Without this key, existing installations can no longer receive updates.**
3. On GitHub, go to **Settings**, **Secrets and variables**, **Actions** and fill in:

| Tab | Name | Value |
|---|---|---|
| Secrets | `TAURI_SIGNING_PRIVATE_KEY` | Contents of `trendknip-updater.key` |
| Secrets | `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` | The password |
| Variables | `TRENDKNIP_UPDATE_PUBKEY` | Contents of `trendknip-updater.key.pub` |
| Variables | `TRENDKNIP_UPDATE_URL` | Address of `latest.json`, with `{channel}` in it |
| Variables | `TRENDKNIP_DOWNLOAD_URL` | Address of the folder with installers, with `{version}` in it |

The app replaces `{channel}` with `stable` or `beta`. Both addresses must work without logging in. This repository is private, so that takes a separate public repository (decision B2 in [DECISIONS.md](DECISIONS.md)). For example:

```
TRENDKNIP_UPDATE_URL    https://github.com/<owner>/<releases-repo>/releases/download/{channel}/latest.json
TRENDKNIP_DOWNLOAD_URL  https://github.com/<owner>/<releases-repo>/releases/download/v{version}
```

The public repository then has a fixed release `stable` and a fixed release `beta`, with only `latest.json` in them.

## Having installers built

1. On GitHub, go to **Actions**, **Desktop installers**, **Run workflow**. The button only appears once the workflow is in `main`.
2. Choose the branch and the platform: `both`, `macos`, or `windows`. **The first time, run `windows` and only then `macos`.** Windows is the cheaper runner and has the most that is still unknown.
3. When the run is done, the installers are at the bottom of its page, for 7 days.

The workflow also tests every installer: installing, starting, quitting, a crash, installing over an existing version, and uninstalling.

### Costs

The workflow never starts by itself with a pull request. In a private repository, macOS costs $0.062 and Windows $0.010 per minute once the included credit is used up ([chapter 4.4](../SPECIFICATION.md#44-building-with-github-actions)). With 25 minutes of macOS and 30 minutes of Windows that is about $1.85 per run `[inference]`. The real duration has not been measured yet.

## Releasing a version

1. Put the new version number in all files: `python3 scripts/set_version.py 1.2.0`
2. If you like, write the text for the update screen in `docs/releases/1.2.0.md`.
3. Merge this into `main` and tag it: `git tag v1.2.0 && git push origin v1.2.0`
4. The workflow creates a **draft release** with the installers and `latest.json`. Only people with access to the repository can see it.
5. Test the installers yourself. Then put all files in release `v1.2.0` of the public repository and, last of all, `latest.json` in `stable`, `beta`, or both. Only then do users see the update.

An update that users already have cannot be taken back. If it has a mistake, release a higher version.

## Building it yourself

| | macOS (Apple Silicon) | Windows (x64) |
|---|---|---|
| Needed | uv, Node 22, Rust, Xcode Command Line Tools | uv, Node 22, Rust, Visual Studio Build Tools with C++, Git Bash |
| Build | `scripts/build_macos.sh` | `scripts/build_windows.sh` |
| Test | `uv run --no-project --python 3.12 scripts/smoke_installed.py build/artifacts/TrendKnip_<version>_aarch64.dmg` | `uv run --no-project --python 3.12 scripts/smoke_installed.py build/artifacts/TrendKnip_<version>_x64-setup.exe` |

The result is in `build/artifacts/`. The build stops when a download is not what it should be, when an npm or Rust licence has not been approved (`scripts/collect_licenses.py`), when a path is too long for Windows, or when the installer is larger than 500 MB. The test stops when TrendKnip is already installed.

The app is not signed by Apple or Microsoft (decision B3 in [DECISIONS.md](DECISIONS.md)), so the system gives a warning at the first start. `build_macos.sh` can already sign with a Developer ID and notarise. For that, set `APPLE_SIGNING_IDENTITY`, `APPLE_API_KEY`, `APPLE_API_ISSUER`, and `APPLE_API_KEY_PATH`. The workflow does not use this yet.

## What has been tested

| Part | Status |
|---|---|
| Starting, quitting, and a crash of the app on Linux | Tested, also in CI with `scripts/test_shell_linux.sh` |
| Cleaning up by the Windows installer and uninstaller | The steps were tested with Wine and test files. Old files are gone. User data and keys stay, unless you tick "Delete the application data". |
| Stopping background processes by the Windows installer | Not tested, Wine has no PowerShell |
| Building and installing on a real Mac and on Windows | Not tested. Start the workflow for that. |
| An update from within the app on macOS and Windows | Not tested. The workflow only tests installing again. |
| Signing and notarising with Apple | Not tested |
