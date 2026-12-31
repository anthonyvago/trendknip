#!/usr/bin/env bash
# Build the Windows installer (x64). Run in Git Bash. See docs/BUILDING.md.
#
# The runtime is part of the installer through bundle.resources in
# src-tauri/tauri.windows.conf.json. Tauri only reads that file on Windows.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib/build_common.sh"

case "$(uname -s)" in
  MINGW* | MSYS*) ;;
  *) fail "This script only runs on Windows, in Git Bash." ;;
esac

prepare_build

step "Building the app and the installer"
bundles="$ROOT/src-tauri/target/release/bundle/nsis"
rm -rf "$bundles"
# shellcheck disable=SC2046  # one option per word
(cd "$ROOT/src-tauri" && tauri build --bundles nsis $(build_options))
check_program "$ROOT/src-tauri/target/release/trendknip.exe"

name="TrendKnip_${VERSION}_x64-setup.exe"
[ -f "$bundles/$name" ] || fail "Tauri did not create $name"
cp "$bundles/$name" "$ARTIFACTS/"

check_size "$ARTIFACTS/$name"
sign_update "$ARTIFACTS/$name"
finish_build
