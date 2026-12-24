#!/usr/bin/env bash
# Install the personality injector into the DSH desktop profile.
# Usage: ./install.sh [path/to/Universal-Personality.md]
# Run this once per Mac. It only touches: this repo, and the profile's package.json.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROFILE="${DSH_PROFILE_DIR:-$HOME/.dsh/profiles/desktop}"
MANIFEST="$PROFILE/package.json"

if [ ! -f "$MANIFEST" ]; then
  echo "error: profile manifest not found at $MANIFEST" >&2
  echo "       run DSH once on this machine, or set DSH_PROFILE_DIR." >&2
  exit 1
fi

# Fail early if a plain-text API key ever lands in the overlay.
if [ -n "${1:-}" ]; then
  if grep -qE 'sk-[A-Za-z0-9]{20,}' "$1"; then
    echo "error: $1 looks like it contains an API key. Remove it first." >&2
    exit 1
  fi
fi

node - "$MANIFEST" "$REPO" <<'NODE'
const [manifestPath, repo] = process.argv.slice(2);
const fs = require('fs');
const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
manifest.dependencies = manifest.dependencies || {};
manifest.dependencies['@local/dsh-personality'] = `link:${repo}`;
manifest.dsh = manifest.dsh || {};
manifest.dsh.profile = manifest.dsh.profile || {};
const bundles = (manifest.dsh.profile.bundles = manifest.dsh.profile.bundles || []);
if (!bundles.includes('@local/dsh-personality')) bundles.push('@local/dsh-personality');
fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n');
NODE

if command -v pnpm >/dev/null 2>&1; then
  (cd "$PROFILE" && pnpm install --no-frozen-lockfile >/dev/null)
else
  echo "warning: pnpm not found on PATH." >&2
  echo "         The dependency was recorded; run 'pnpm install' in $PROFILE yourself," >&2
  echo "         or install the bundle from Plugins > Add plugin pointing at $REPO." >&2
  exit 2
fi

echo "installed @local/dsh-personality from $REPO into $PROFILE"
echo "restart DSH (or start a new session) to load it, then run ./verify.sh"
