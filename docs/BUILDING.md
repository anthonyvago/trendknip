# Building installers

You build a macOS installer on a Mac and a Windows installer on Windows. GitHub Actions does both, so you do not need a Mac and a Windows PC yourself.

## The key for updates

**Do this once, before the first version.** The app only installs an update that was signed with your key. A version that was built without the key can never update itself, so a release does not start without it.

You need about ten minutes and your password manager. Never send the private key or the password to anyone, and never put them in a chat or in this repository.

### 1. Make the key

Run this on your own computer. It downloads the official tool of Tauri, the framework of the app. When it asks for a password, make up a long one and save it in your password manager. You do not see what you type.

**Windows:** open the app "PowerShell" and paste:

```powershell
cd $HOME
curl.exe -L -o cargo-tauri.zip https://github.com/tauri-apps/tauri/releases/download/tauri-cli-v2.13.1/cargo-tauri-x86_64-pc-windows-msvc.zip
Expand-Archive -Force cargo-tauri.zip cargo-tauri
.\cargo-tauri\cargo-tauri.exe signer generate -w $HOME\trendknip-updater.key
```

**Mac:** open the app "Terminal" and paste:

```bash
cd ~
curl -L -o cargo-tauri.zip https://github.com/tauri-apps/tauri/releases/download/tauri-cli-v2.13.1/cargo-tauri-aarch64-apple-darwin.zip
unzip -o cargo-tauri.zip -d cargo-tauri
./cargo-tauri/cargo-tauri signer generate -w ~/trendknip-updater.key
```

### 2. Give it to GitHub

The commands copy a value, so you can paste it right away. **The private key only goes to the page for secrets.**

1. Open [New secret](https://github.com/anthonyvago/trendknip/settings/secrets/actions/new). Name: `TAURI_SIGNING_PRIVATE_KEY`. Value: run the command and paste.

   Windows:

   ```powershell
   Get-Content -Raw $HOME\trendknip-updater.key | Set-Clipboard
   ```

   Mac:

   ```bash
   pbcopy < ~/trendknip-updater.key
   ```

2. Open [New secret](https://github.com/anthonyvago/trendknip/settings/secrets/actions/new) again. Name: `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`. Value: the password.
3. Open [New variable](https://github.com/anthonyvago/trendknip/settings/variables/actions/new). Name: `TRENDKNIP_UPDATE_PUBKEY`. Value: run the command and paste.

   Windows:

   ```powershell
   Get-Content -Raw $HOME\trendknip-updater.key.pub | Set-Clipboard
   ```

   Mac:

   ```bash
   pbcopy < ~/trendknip-updater.key.pub
   ```

### 3. Keep the key

Save the contents of `trendknip-updater.key` in your password manager, next to the password. Then delete the file, `cargo-tauri.zip`, and the folder `cargo-tauri` from your computer. GitHub never shows a secret again, so your password manager has the only copy.

**If you lose the key or the password,** installed apps can no longer get updates. You then make a new key and everyone has to download and install the next version by hand once. Their projects stay. **If someone else gets the key,** also make a new one, because that person could sign an update.

## Having installers built

1. Go to [Desktop installers](https://github.com/anthonyvago/trendknip/actions/workflows/desktop.yml) and click **Run workflow**. The button only appears once the workflow is in `main`.
2. Choose the branch and what to do:

| What to do | Result |
|---|---|
| `installers` | Installers to try out. When the run is done, they are at the bottom of its page, for 7 days. |
| `draft release` | The same, plus a draft release. See [Releasing a version](#releasing-a-version). |
| `speech measurement` | No installers. Compares speech recognition on the processor and the graphics chip of a Mac, see [chapter 7.3](../SPECIFICATION.md#73-transcription). |
| `update test` | No installers. Checks on a real Mac and Windows computer whether the app can update itself. |

With `installers` and `draft release`, the workflow also tests every installer: installing, starting, quitting, a crash, installing over an existing version, and uninstalling.

`update test` builds the app twice, with a key that only exists during the test. It installs the older one and clicks on the buttons in its window. A damaged update has to be refused. The right one has to be installed, and the new version has to start with all data still there. An ordinary build stops if anything of this test is in the program.

If only `scripts/update_test.py` changed after a failed test, fill in the number of that run under "number of an earlier run". The test then uses the builds of that run, for up to 3 days. The number is in the address of the run. Never install those builds yourself.

### Costs

Nothing, as long as this repository is public: GitHub does not charge for its standard computers then ([chapter 4.4](../SPECIFICATION.md#44-building-with-github-actions)). The workflow never starts by itself.

## Releasing a version

1. Raise the version number: `python3 scripts/set_version.py 1.2.0`. If you like, write what is new in `docs/releases/1.2.0.md`; the app shows that text. Merge this into `main`. You can also ask Claude: "Prepare version 1.2.0".
2. Run [Desktop installers](https://github.com/anthonyvago/trendknip/actions/workflows/desktop.yml) with `draft release` and `both`. It first checks your key.
3. When it is done, open the draft under [Releases](https://github.com/anthonyvago/trendknip/releases). Only you can see it. Download the installers and test them.
4. Click the pencil and then **Publish release**. For a trial version, first tick **Set as a pre-release**.

After that everything goes by itself. The workflow [Publish update](https://github.com/anthonyvago/trendknip/actions/workflows/publish-update.yml) checks the files and offers the version. An app sees it when it starts, or at its daily check:

| You publish | Apps that get it |
|---|---|
| A normal release | Everyone |
| A pre-release | Only people who chose Beta under **Settings** → **Updates** |
| A pre-release that you later change to a normal release | Then everyone |

If the workflow fails, open it, read the message, and click **Re-run jobs**. Until then nobody gets the update.

The releases `stable` and `beta` hold the address of the newest version. **Do not delete them**, and do not remove files from a published release.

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
| An update from within the app on Linux | Tested, also in CI with `scripts/test_update.sh`. Linux has no installer, so this replaces only the program. |
| An update from within the app on macOS and Windows | Not tested yet. Run the workflow with `update test`. |
| Offering a release to installed apps | Tested with an imitation of GitHub. The first real release has to show it. |
| Signing and notarising with Apple | Not tested |
