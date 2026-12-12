#!/usr/bin/env bash
# Where is Frank working right now? Files ranked by lines he changed in the last N days (default 14).
# Use before starting a plan item: if its files are in the top of this list, pick another item.
set -euo pipefail
DAYS="${1:-14}"
HQ="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(git -C "$HQ" rev-parse --path-format=absolute --git-common-dir)/.."
git -C "$REPO" log origin/dev --since="$DAYS days ago" --author=setiastro --numstat --format= \
  -- 'src/setiastro/saspro/*.py' ':(exclude)src/setiastro/saspro/translations/*' \
  | awk '$1 ~ /^[0-9]+$/ {c[$3]+=$1+$2; n[$3]++} END {for (f in c) printf "%7d lines %3d commits  %s\n", c[f], n[f], f}' \
  | sort -rn | head -"${2:-25}"
