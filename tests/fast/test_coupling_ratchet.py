"""Runtime-coupling ratchet (PLAN.md §9, S8.1): these counts may only fall.

Frank's point on draft 1: module-level imports are acyclic, and the coupling to the main window happens
at run time (parent walks, find-main-window helpers, getattr(mw, ...)). An import contract can't see
that, so this test counts it in the source of SASPRO_SRC and compares with golden/coupling.json.

- A count above its ceiling fails: new coupling was added (by us, or upstream: then record a finding).
- A count below its ceiling fails too, with the new value, so the ceiling is lowered in the same PR
  (SASPRO_UPDATE_GOLDEN=1 rewrites it). That keeps the ratchet tight.
The same patterns as scripts/metrics.sh.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import setiastro.saspro as _pkg

PKG = Path(_pkg.__file__).resolve().parent
GOLDEN = Path(__file__).parent / "golden" / "coupling.json"

PATTERNS = {
    "main_window_finders": r"def _?(?:find|get)_main_?window\w*",
    "top_level_widgets_calls": r"topLevelWidgets\(\)",
    "getattr_on_main_window": r"getattr\((?:mw|main|main_window|self\._main|self\.main_window|self\.mw),",
    "qsettings_constructions": r"QSettings\(",
}


def _sources():
    for p in PKG.rglob("*.py"):
        if "translations" in p.parts or "__pycache__" in p.parts:
            continue
        yield p, p.read_text(encoding="utf-8", errors="ignore")


def _method_body(text: str, name: str) -> str:
    m = re.search(rf"^    def {name}\(.*?(?=^    def |\Z)", text, re.S | re.M)
    return m.group(0) if m else ""


def counts() -> dict[str, int]:
    out = {k: 0 for k in PATTERNS}
    for _, text in _sources():
        for k, pat in PATTERNS.items():
            out[k] += len(re.findall(pat, text))
    mw = (PKG / "gui" / "main_window.py").read_text(encoding="utf-8", errors="ignore")
    drop = _method_body(mw, "_handle_command_drop_impl")
    replay = _method_body(mw, "replay_last_action_on_base")
    out["drop_handler_if_cid_branches"] = len(re.findall(r"^\s+(?:el)?if cid ", drop, re.M))
    out["replay_if_branches"] = len(re.findall(r"^\s+(?:el)?if ", replay, re.M))
    out["drop_handler_message_boxes"] = len(re.findall(r"QMessageBox\.", drop))
    return out


# Counts that fall on our S2 branch before it merges: the ceiling stays at upstream's value until then
# (lower it when the S2 PR merges, and drop the entry). Key -> the item that lowers it.
_PENDING_FALL = {
    "getattr_on_main_window": "S2.3a (one replay record: the remember/getattr fallbacks go)",
    "drop_handler_if_cid_branches": "S2.3b (each tool on the one path loses its drop branch)",
    "drop_handler_message_boxes": "S2.3b (those branches' message boxes go with them)",
    "replay_if_branches": "S2.3b (each tool on the one path loses its replay branch)",
    "qsettings_constructions": "S2.3b (WaveScale HDR's headless guard goes with its hidden dialog)",
}


def test_coupling_counts_only_fall():
    now = counts()
    if os.environ.get("SASPRO_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
    ceiling = json.loads(GOLDEN.read_text())
    grew = {k: (ceiling.get(k), v) for k, v in now.items() if ceiling.get(k) is not None and v > ceiling[k]}
    fell = {k: (ceiling[k], v) for k, v in now.items() if ceiling.get(k) is not None and v < ceiling[k]
            and k not in _PENDING_FALL}
    assert not grew, f"coupling grew (ceiling, now): {grew}"
    assert not fell, f"coupling fell, lower the ceiling with SASPRO_UPDATE_GOLDEN=1 (ceiling, now): {fell}"
