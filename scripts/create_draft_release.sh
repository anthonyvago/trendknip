#!/usr/bin/env bash
# Put the installers in a draft release on GitHub. Called by desktop.yml.
#
#   VERSION=1.2.0 GH_REPO=owner/name scripts/create_draft_release.sh FOLDER
#
# A draft is only visible to people with access to the repository. Publishing it is
# up to the owner; publish-update.yml then offers it to the installed apps.
# DOWNLOAD_URL is the public address of the files, where {version} is replaced;
# PUBKEY is the public key in the app.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
artifacts="$1"
tag="v$VERSION"
work="$(mktemp -d)"
trap 'rm -r "$work"' EXIT

changes="$root/docs/releases/$VERSION.md"
if [ ! -f "$changes" ]; then
  changes="$work/changes.md"
  echo "TrendKnip $VERSION" >"$changes"
fi
{
  cat "$changes"
  echo
  echo "**Download**"
  echo
  echo "- Windows: \`TrendKnip_${VERSION}_x64-setup.exe\`"
  echo "- Mac with an Apple chip: \`TrendKnip_${VERSION}_aarch64.dmg\`"
  echo
  echo "The other files are for updates from within the app."
} >"$work/notes.md"

# Stops when a signature is missing or made with another key.
url="${DOWNLOAD_URL:-https://github.com/$GH_REPO/releases/download/v{version\}}"
python3 "$root/scripts/make_update_manifest.py" --artifacts "$artifacts" \
  --version "$VERSION" --base-url "${url//\{version\}/$VERSION}" \
  --notes-file "$changes" --pubkey "$PUBKEY" --output "$artifacts/latest.json"

if draft="$(gh release view "$tag" --json isDraft --jq .isDraft 2>/dev/null)"; then
  if [ "$draft" != true ]; then
    echo "::error::Release $tag is already published. Choose a new version." >&2
    exit 1
  fi
  gh release upload "$tag" "$artifacts"/* --clobber
else
  gh release create "$tag" "$artifacts"/* --draft --title "TrendKnip $VERSION" \
    --notes-file "$work/notes.md" --target "$GITHUB_SHA"
fi
