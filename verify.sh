#!/usr/bin/env bash
# Sanity check: is the personality injector wired into the profile?
# Exit 0 = armed, 1 = naked.
set -euo pipefail

PROFILE="${DSH_PROFILE_DIR:-$HOME/.dsh/profiles/desktop}"
MANIFEST="$PROFILE/package.json"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

fail() { echo "NOT ARMED: $1"; exit 1; }

[ -f "$MANIFEST" ] || fail "no profile manifest at $MANIFEST"
grep -q '"@local/dsh-personality": "link:' "$MANIFEST" || fail "dependency missing from profile package.json"
awk '/"bundles":/,/\]/' "$MANIFEST" | grep -q '"@local/dsh-personality"' \
  || fail "bundle not enabled in dsh.profile.bundles (enable it in Plugins, or rerun install.sh)"
[ -e "$PROFILE/node_modules/@local/dsh-personality" ] || fail "node_modules link missing (run pnpm install in the profile)"
[ -f "$REPO/universal-personality.md" ] || fail "overlay file missing in $REPO"
[ -s "$REPO/universal-personality.md" ] || fail "overlay file is empty"

LIVE="$(cd "$PROFILE/node_modules/@local" 2>/dev/null && pwd -P)/dsh-personality"
LIVE_DIR="$(cd "$LIVE" 2>/dev/null && pwd -P || true)"
if [ -n "$LIVE_DIR" ] && [ "$LIVE_DIR" != "$REPO" ]; then
  echo "note: profile links to $LIVE_DIR, not $REPO (synced checkout? fine if it has the same content)"
fi

if command -v dsh >/dev/null 2>&1 && [ -n "${DSH_PROFILE:-desktop}" ]; then
  dsh --profile "${DSH_PROFILE:-desktop}" --dump-config 2>/dev/null | grep -q 'personality-injector' \
    || fail "bundle patch does not appear in the composed config"
fi

echo "ARMED: injector linked, overlay present ($(wc -l < "$REPO/universal-personality.md" | tr -d ' ') lines)."
echo "Final proof: start a new session and ask it to repeat its personality rules verbatim."
