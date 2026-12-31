# shellcheck shell=bash
# Shared by build_macos.sh and build_windows.sh. Source it, do not run it.
# Must work in bash 3.2 (macOS) and in Git Bash.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ARTIFACTS="$ROOT/build/artifacts"
MAX_INSTALLER_MB=500 # SPECIFICATION.md, 13.4

# shellcheck source=../pins.env
source "$ROOT/scripts/pins.env"

# Keep the keys as shell variables, but out of the environment of npm, cargo, and
# everything they run. Only the signing commands receive them.
export -n TAURI_SIGNING_PRIVATE_KEY TAURI_SIGNING_PRIVATE_KEY_PASSWORD
export -n APPLE_SIGNING_IDENTITY APPLE_API_KEY APPLE_API_ISSUER APPLE_API_KEY_PATH

# scripts/test_update.sh sets this for a build that updates itself from a test server.
UPDATE_TEST="${TRENDKNIP_UPDATE_TEST:-}"
UPDATE_TEST_NOTICE="built for scripts/test_update.sh and may not be released" # update_test.rs
UPDATE_TEST_SERVER="http://127.0.0.1:47911"

step() { echo "==> $*"; }

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

# uv is needed for the backend anyway, and brings the same Python everywhere.
run_python() { uv run --quiet --no-project --python "${PYTHON_VERSION%.*}" "$@"; }

tauri() { npx --yes "@tauri-apps/cli@$TAURI_CLI_VERSION" "$@"; }

# Arguments of "tauri build", one per line.
build_options() {
  echo "--ci"
  if [ -n "$UPDATE_TEST" ]; then
    printf '%s\n' --config update-test.conf.json
    # Windows has remote debugging, so there the real program is tested.
    if [ "$(uname -s)" = Darwin ]; then printf '%s\n' --features update-test; fi
  fi
}

contains() { LC_ALL=C grep -aqF -- "$2" "$1"; }

# Look inside the finished program: nothing of the update test may be in a normal
# build, and the address and key for updates have to be the ones of this build.
check_program() {
  local program="$1" url key
  url="$(printf '%s' "${TRENDKNIP_UPDATE_URL:-}" | tr -d '\r\n')"
  key="$(printf '%s' "${TRENDKNIP_UPDATE_PUBKEY:-}" | tr -d '\r\n')"
  if [ -z "$UPDATE_TEST" ]; then
    ! contains "$program" "$UPDATE_TEST_NOTICE" || fail "The program contains the remote control of the update test."
    ! contains "$program" "$UPDATE_TEST_SERVER" || fail "The program contains the address of the update test."
  elif [ "$(uname -s)" != Darwin ] || contains "$program" "$UPDATE_TEST_NOTICE"; then
    echo "    This build is only for the update test."
  else
    fail "The remote control of the update test is missing, so its check would not work either."
  fi
  if [ -n "$url" ] && [ -n "$key" ]; then
    contains "$program" "$url" || fail "The program does not contain $url."
    contains "$program" "$key" || fail "The program does not contain the public key for updates."
  fi
}

prepare_build() {
  local tool
  for tool in uv npm npx cargo; do
    command -v "$tool" >/dev/null || fail "$tool is not installed. See docs/BUILDING.md."
  done
  VERSION="$(run_python "$ROOT/scripts/set_version.py" --check | tr -d '\r')"
  step "TrendKnip $VERSION"
  if [ -z "${TRENDKNIP_UPDATE_URL:-}" ] || [ -z "${TRENDKNIP_UPDATE_PUBKEY:-}" ]; then
    echo "    TRENDKNIP_UPDATE_URL or TRENDKNIP_UPDATE_PUBKEY is not set:"
    echo "    this build reports that updates are not configured."
  fi
  case "$UPDATE_TEST/${TRENDKNIP_UPDATE_URL:-}" in
    / | /https://* | 1/"$UPDATE_TEST_SERVER"/*) ;;
    *) fail "TRENDKNIP_UPDATE_URL has to start with https://." ;;
  esac

  rm -rf "$ARTIFACTS"
  mkdir -p "$ARTIFACTS"
  run_python "$ROOT/scripts/prepare_runtime.py"

  step "Building the interface"
  (cd "$ROOT/frontend" && npm ci --no-fund --no-audit && npm run build)

  step "Collecting the licence texts of the interface and the shell"
  run_python "$ROOT/scripts/collect_licenses.py"
}

# Sign a file for the app updater. Separate from Apple or Windows code signing.
sign_update() {
  if [ -z "${TAURI_SIGNING_PRIVATE_KEY:-}" ]; then
    echo "    TAURI_SIGNING_PRIVATE_KEY is not set: no update signature for $(basename "$1")"
    return
  fi
  step "Signing the update $(basename "$1")"
  # An empty password is passed on too; without one the command would wait for input.
  TAURI_SIGNING_PRIVATE_KEY="$TAURI_SIGNING_PRIVATE_KEY" \
    TAURI_SIGNING_PRIVATE_KEY_PASSWORD="${TAURI_SIGNING_PRIVATE_KEY_PASSWORD:-}" \
    tauri signer sign --app-version "$VERSION" "$1" </dev/null >/dev/null
  [ -s "$1.sig" ] || fail "No signature was written for $1"
}

check_size() {
  local mb=$(($(wc -c <"$1") / 1000000))
  echo "    $(basename "$1"): $mb MB"
  [ "$mb" -le "$MAX_INSTALLER_MB" ] || fail "The installer is larger than $MAX_INSTALLER_MB MB."
}

finish_build() {
  step "Finished: $ARTIFACTS"
  ls -lh "$ARTIFACTS"
}
