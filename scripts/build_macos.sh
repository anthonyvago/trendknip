#!/usr/bin/env bash
# Build the macOS app and disk image (Apple Silicon). See docs/BUILDING.md.
#
# Without APPLE_SIGNING_IDENTITY the app gets an ad-hoc signature, which is enough
# for your own use (SPECIFICATION.md, decision B3). With it, the app is signed with
# a Developer ID, and notarised when APPLE_API_KEY, APPLE_API_ISSUER, and
# APPLE_API_KEY_PATH are set as well.
#
# The order of the steps follows scripts/build_macos_arm.sh from
# zhouxiaoka/autoclip (MIT), see THIRD_PARTY_NOTICES.md.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib/build_common.sh"

[ "$(uname -s)/$(uname -m)" = "Darwin/arm64" ] || fail "This script only runs on a Mac with Apple Silicon."

ENTITLEMENTS="$ROOT/src-tauri/entitlements.plist"
# The app itself also gets the microphone, unlike Python and the other programs in it.
APP_ENTITLEMENTS="$ROOT/src-tauri/entitlements.app.plist"
IDENTITY="${APPLE_SIGNING_IDENTITY:--}"

use_notary=no
if [ "$IDENTITY" != "-" ]; then
  if [ -n "${APPLE_API_KEY:-}" ] && [ -n "${APPLE_API_ISSUER:-}" ] && [ -n "${APPLE_API_KEY_PATH:-}" ]; then
    use_notary=yes
  else
    echo "    Apple API key not complete: signing without notarisation."
  fi
fi

# Hardened runtime and a timestamp are required for notarisation, but the hardened
# runtime would keep an ad-hoc signed app from loading its own libraries.
sign() {
  if [ "$IDENTITY" = "-" ]; then
    codesign --force --sign - "$@"
  else
    codesign --force --timestamp --options runtime --sign "$IDENTITY" "$@"
  fi
}

# From the inside out: the signature of the app covers everything in it. Not with
# --deep, which skips programs in Contents/Resources.
sign_app() {
  local list="$ROOT/build/macho-files" path
  xattr -cr "$1"
  run_python "$ROOT/scripts/list_macho.py" library "$1/Contents/Resources" >"$list"
  [ -s "$list" ] || fail "No libraries found in the app; is the runtime missing?"
  while IFS= read -r -d '' path; do sign "$path"; done <"$list"

  run_python "$ROOT/scripts/list_macho.py" program "$1/Contents/Resources" >"$list"
  [ -s "$list" ] || fail "No programs found in the app; is the runtime missing?"
  while IFS= read -r -d '' path; do sign --entitlements "$ENTITLEMENTS" "$path"; done <"$list"

  sign --entitlements "$APP_ENTITLEMENTS" "$1"
  codesign --verify --deep --strict "$1"
}

notarise() {
  step "Notarising $(basename "$1")"
  xcrun notarytool submit "$1" --wait --timeout 60m \
    --key "$APPLE_API_KEY_PATH" --key-id "$APPLE_API_KEY" --issuer "$APPLE_API_ISSUER"
}

create_dmg() {
  local staging="$ROOT/build/dmg" attempt
  rm -rf "$staging"
  mkdir -p "$staging"
  cp -R "$1" "$staging/"
  ln -s /Applications "$staging/Applications"
  # hdiutil now and then reports "Resource busy" while macOS indexes the files.
  for attempt in 1 2 3; do
    if hdiutil create -volname TrendKnip -srcfolder "$staging" -fs HFS+ -format ULMO -ov "$2"; then
      rm -rf "$staging"
      return
    fi
    echo "    hdiutil failed (attempt $attempt)"
    sleep 10
  done
  fail "The disk image could not be created."
}

prepare_build

step "Building the app"
bundles="$ROOT/src-tauri/target/release/bundle/macos"
rm -rf "$bundles"
# shellcheck disable=SC2046  # one option per word
(cd "$ROOT/src-tauri" && tauri build --bundles app $(build_options))
app="$bundles/TrendKnip.app"
[ -d "$app" ] || fail "Tauri did not create $app"
check_program "$app/Contents/MacOS/trendknip"

step "Adding the runtime"
mkdir -p "$app/Contents/Resources/resources"
# cp also turns hard links into separate files. In the update archive those would
# become links, which the updater cannot unpack.
cp -R "$ROOT"/src-tauri/resources/{python,backend,ffmpeg,licenses} "$app/Contents/Resources/resources/"

# What macOS says when it asks for the microphone, in the languages of the app.
cp -R "$ROOT"/src-tauri/macos/{en,nl}.lproj "$app/Contents/Resources/"

step "Signing the app ($([ "$IDENTITY" = "-" ] && echo ad-hoc || echo Developer ID))"
sign_app "$app"
if [ "$use_notary" = yes ]; then
  ditto -c -k --keepParent "$app" "$ROOT/build/notarise.zip"
  notarise "$ROOT/build/notarise.zip"
  xcrun stapler staple "$app"
fi

update="$ARTIFACTS/TrendKnip_${VERSION}_aarch64.app.tar.gz"
if [ -n "${TAURI_SIGNING_PRIVATE_KEY:-}" ]; then
  step "Creating the update archive"
  # Without this variable, tar adds a ._ file for every file with extra attributes,
  # and those files break the signature.
  COPYFILE_DISABLE=1 tar -czf "$update" -C "$bundles" TrendKnip.app
fi
sign_update "$update"

step "Creating the disk image"
dmg="$ARTIFACTS/TrendKnip_${VERSION}_aarch64.dmg"
create_dmg "$app" "$dmg"
if [ "$IDENTITY" != "-" ]; then
  codesign --force --timestamp --sign "$IDENTITY" "$dmg"
fi
if [ "$use_notary" = yes ]; then
  notarise "$dmg"
  xcrun stapler staple "$dmg"
fi

check_size "$dmg"
finish_build
