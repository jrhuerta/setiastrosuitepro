#!/usr/bin/env bash
# Recompute the plan's tracking metrics (PLAN.md §9) against a checkout. Default: origin/dev.
# Usage: scripts/metrics.sh [git-ref]
# Prints one markdown table row block to paste into PROGRESS.md.
set -euo pipefail
REF="${1:-origin/dev}"
HQ="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(git -C "$HQ" rev-parse --path-format=absolute --git-common-dir)/.."
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
git -C "$REPO" archive "$REF" src/setiastro/saspro | tar -x -C "$TMP"
PKG="$TMP/src/setiastro/saspro"
SHA="$(git -C "$REPO" rev-parse --short=8 "$REF")"

python3 "$HQ/scripts/imports.py" "$PKG" "$TMP/g.json" >/dev/null
SCC="$(python3 "$HQ/scripts/scc.py" "$TMP/g.json" | awk '{printf "%s modules, %s lines, %s%% in Qt modules; largest cycle (incl. function-local imports) %s modules / %s lines; module-level cycle size %s", $3, $5, $7, $11, $12, $14}')"

py() { grep -rE --include='*.py' --exclude-dir=translations "$@" "$PKG" || true; }
count() { py -o "$1" | wc -l; }
branches="$(awk '/def _handle_command_drop_impl/{f=1;next} f&&/^    def /{exit} f' "$PKG/gui/main_window.py" | grep -cE '^\s+(el)?if cid ' || true)"
replay="$(awk '/def replay_last_action_on_base/{f=1;next} f&&/^    def /{exit} f' "$PKG/gui/main_window.py" | grep -cE '^\s+(el)?if ' || true)"
registry="$(ls "$PKG"/tool_specs/*.py | grep -vc __init__)"
finders="$(count 'def _?(find|get)_main_?window\w*')"
toplevel="$(count 'topLevelWidgets\(\)')"
getattr_mw="$(count 'getattr\((mw|main|main_window|self\._main|self\.main_window|self\.mw),')"
qsettings="$(count 'QSettings\(')"
exc="$(count 'except Exception')"

echo "### Metrics @ $SHA ($(date +%F))"
echo "| metric | value |"
echo "|---|---|"
echo "| import graph | $SCC |"
echo "| \`if cid\` branches in \`_handle_command_drop_impl\` | $branches |"
echo "| \`if\` branches in \`replay_last_action_on_base\` | $replay |"
echo "| tools with a ToolSpec | $registry |"
echo "| main-window finder functions | $finders |"
echo "| \`topLevelWidgets()\` calls | $toplevel |"
echo "| \`getattr(<main window>, …)\` calls | $getattr_mw |"
echo "| \`QSettings(\` sites | $qsettings |"
echo "| \`except Exception\` | $exc |"
