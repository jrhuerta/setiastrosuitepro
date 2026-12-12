#!/usr/bin/env bash
# Bring the fork up to date with upstream and report what Frank changed since the last sync.
# Usage: scripts/sync.sh            (run from anywhere inside the repo)
#        NO_PUSH=1 scripts/sync.sh  (report only: does not move fork/dev or .last-sync)
# Writes: nothing in the app tree. Prints a report; append the interesting part to PROGRESS.md.
set -euo pipefail

HQ="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(git -C "$HQ" rev-parse --path-format=absolute --git-common-dir)/.."
STATE="${SYNC_STATE:-$HQ/.last-sync}"            # sha of origin/dev at the previous sync (tracked)
WATCH="$HQ/scripts/watch.txt"      # paths that open plan items depend on (one per line)

git -C "$REPO" fetch -q origin dev
git -C "$REPO" fetch -q fork
NEW="$(git -C "$REPO" rev-parse origin/dev)"
OLD="$(cat "$STATE" 2>/dev/null || echo "$NEW")"

echo "## Upstream sync $(date +%F) — origin/dev ${OLD:0:8} → ${NEW:0:8}"
if [ "$OLD" = "$NEW" ]; then echo "No new upstream commits."; fi
git -C "$REPO" log --format='- %h %ad %s' --date=short "$OLD..$NEW" || true

echo
echo "### Files changed upstream that open plan items depend on"
if [ -f "$WATCH" ] && [ "$OLD" != "$NEW" ]; then
  git -C "$REPO" diff --stat=200 "$OLD" "$NEW" -- $(grep -v '^#' "$WATCH" | xargs) | sed 's/^/    /' || true
else
  echo "    (none)"
fi

echo
echo "### Our open branches that now conflict with origin/dev"
for b in $(git -C "$REPO" for-each-ref --format='%(refname:short)' refs/heads/refactor/); do
  if git -C "$REPO" merge-tree --write-tree origin/dev "$b" >/dev/null 2>&1; then
    echo "    ok        $b"
  else
    echo "    CONFLICT  $b   → rebase it (our job, never Frank's)"
  fi
done

# Keep fork/dev an exact mirror of upstream dev. We never commit to dev ourselves.
if [ -n "${NO_PUSH:-}" ]; then echo; echo "(NO_PUSH: fork/dev and .last-sync left unchanged)"; exit 0; fi
git -C "$REPO" push -q fork "origin/dev:refs/heads/dev" || echo "warning: could not push fork/dev"
echo "$NEW" > "$STATE"
