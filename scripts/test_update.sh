#!/usr/bin/env bash
# Does the installed app really update itself? Builds it twice, with a key that only
# exists during this test, installs the older one, and lets it update to the newer one.
# See scripts/update_test.py.
#
#   scripts/test_update.sh          build and test
#   scripts/test_update.sh --build  only build, into build/update-test
#   scripts/test_update.sh --test   only test what is there
#
# On macOS and Windows this installs TrendKnip for real, so only run it in GitHub
# Actions or on a computer without TrendKnip. On Linux, which has no installer, it
# replaces the program of a development build. That needs the packages of
# test_shell_linux.sh.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib/build_common.sh"

work="$ROOT/build/update-test"
old="$(run_python "$ROOT/scripts/set_version.py" --check | tr -d '\r')"
new="${old%.*}.$((${old##*.} + 1))"

# shellcheck disable=SC2317,SC2329  # called by the trap
restore_version() { run_python "$ROOT/scripts/set_version.py" "$old" >/dev/null; }

build_linux() {
  (cd "$ROOT/frontend" && npm run build)
  mkdir -p "$ROOT"/src-tauri/resources/{python,backend,ffmpeg,licenses} "$ARTIFACTS"
  # shellcheck disable=SC2086  # may hold several options
  (cd "$ROOT/src-tauri" &&
    TAURI_CONFIG="$(cat update-test.conf.json)" \
      cargo build ${CARGO_OPTIONS:-} --features tauri/custom-protocol,update-test)
  cp "$ROOT/src-tauri/target/debug/trendknip" "$ARTIFACTS/trendknip"
  VERSION="$1" sign_update "$ARTIFACTS/trendknip"
}

build() {
  local version
  rm -rf "$work"
  mkdir -p "$work"
  trap restore_version EXIT

  step "Making a key for this test"
  (cd "$work" && tauri signer generate --ci --write-keys test.key >/dev/null)
  TRENDKNIP_UPDATE_PUBKEY="$(cat "$work/test.key.pub")"
  TAURI_SIGNING_PRIVATE_KEY="$(cat "$work/test.key")"
  rm "$work/test.key"
  export TRENDKNIP_UPDATE_TEST=1 TRENDKNIP_UPDATE_PUBKEY
  export TRENDKNIP_UPDATE_URL="$UPDATE_TEST_SERVER/{channel}/latest.json"

  for version in "$old" "$new"; do
    step "Building version $version"
    run_python "$ROOT/scripts/set_version.py" "$version" >/dev/null
    rm -rf "$ARTIFACTS"
    case "$(uname -s)" in
      Darwin) TAURI_SIGNING_PRIVATE_KEY="$TAURI_SIGNING_PRIVATE_KEY" "$ROOT/scripts/build_macos.sh" ;;
      Linux) build_linux "$version" ;;
      *) TAURI_SIGNING_PRIVATE_KEY="$TAURI_SIGNING_PRIVATE_KEY" "$ROOT/scripts/build_windows.sh" ;;
    esac
    mv "$ARTIFACTS" "$work/$version"
  done
  restore_version
}

run_test() {
  local test=(--old "$old" --new "$new" "$work")
  [ -d "$work/$old" ] && [ -d "$work/$new" ] || fail "There are no builds of $old and $new in $work."
  case "$(uname -s)" in
    # Files from GitHub Actions lose the permission to run.
    Linux) chmod +x "$work"/*/trendknip && "$ROOT/scripts/test_shell_linux.sh" --update "${test[@]}" ;;
    *) run_python "$ROOT/scripts/update_test.py" "${test[@]}" ;;
  esac
}

case "${1:-}" in
  --build) build ;;
  --test) run_test ;;
  "")
    build
    run_test
    ;;
  *) fail "Unknown option: $1" ;;
esac
