#!/usr/bin/env bash
# Put the installers in a draft release on GitHub. Called by desktop.yml.
#
#   VERSION=1.2.0 GH_REPO=owner/name scripts/create_draft_release.sh FOLDER
#
# A draft is only visible to people with access to the repository. Publishing it is
# up to the owner. DOWNLOAD_URL is the public address of the files, where {version}
# is replaced; PUBKEY is the public key in the app.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
artifacts="$1"
tag="v$VERSION"

notes="$root/docs/releases/$VERSION.md"
if [ ! -f "$notes" ]; then
  notes="$(mktemp)"
  echo "TrendKnip $VERSION" >"$notes"
fi

if compgen -G "$artifacts/*.sig" >/dev/null; then
  url="${DOWNLOAD_URL:-https://github.com/$GH_REPO/releases/download/v{version\}}"
  python3 "$root/scripts/make_update_manifest.py" --artifacts "$artifacts" \
    --version "$VERSION" --base-url "${url//\{version\}/$VERSION}" \
    --notes-file "$notes" --pubkey "${PUBKEY:-}" --output "$artifacts/latest.json"
else
  echo "::warning::No update signatures, so no latest.json: installed apps will not see this version."
fi

if draft="$(gh release view "$tag" --json isDraft --jq .isDraft 2>/dev/null)"; then
  if [ "$draft" != true ]; then
    echo "::error::Release $tag is already published. Choose a new version." >&2
    exit 1
  fi
  gh release upload "$tag" "$artifacts"/* --clobber
else
  gh release create "$tag" "$artifacts"/* --draft --title "TrendKnip $VERSION" \
    --notes-file "$notes" --target "$GITHUB_SHA"
fi
