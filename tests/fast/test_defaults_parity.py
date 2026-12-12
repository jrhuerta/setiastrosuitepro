"""Defaults parity: what a dialog starts with == the ToolSpec default == the ops/commands.py default.

Rule R1: the dialog is the source of truth. dc580287 fixed five defaults (Levels K, ABE ds 4, Curves
1.0, CLAHE 128 px, knee) that had drifted between the dialog and the headless paths; this test finds
that class of bug before a user does.

Each dialog is built offscreen on a fresh document and asked for `get_preset()`. Every key it returns
is compared with the same key in the ToolSpec (if the tool is migrated) and in ops/commands.py (if it
has a CommandSpec). KNOWN holds today's disagreements: a new one fails (drift), and a fixed one fails
too until it is removed here (so the list only shrinks).
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

if "SASPRO_TEST_SANDBOX" not in os.environ:          # never touch the user's real QSettings
    _sb = tempfile.mkdtemp(prefix="saspro-defaults-")
    os.environ["SASPRO_TEST_SANDBOX"] = _sb
    for _n in ("config", "data", "cache"):
        os.makedirs(os.path.join(_sb, _n), exist_ok=True)
    os.environ.setdefault("XDG_CONFIG_HOME", os.path.join(_sb, "config"))
    os.environ.setdefault("XDG_DATA_HOME", os.path.join(_sb, "data"))
    os.environ.setdefault("XDG_CACHE_HOME", os.path.join(_sb, "cache"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "characterization"))
import _support  # noqa: E402


def _build(tool, stub, doc, dm):
    """Construct the tool's dialog the way the main window does, offscreen."""
    if tool == "clahe":
        from setiastro.saspro.clahe import CLAHEDialogPro
        return CLAHEDialogPro(stub, doc)
    if tool == "halo_b_gon":
        from setiastro.saspro.halobgon import HaloBGonDialogPro
        return HaloBGonDialogPro(stub, doc)
    if tool == "remove_green":
        from setiastro.saspro.remove_green import RemoveGreenDialog
        return RemoveGreenDialog(stub, doc)
    if tool == "wavescale_hdr":
        from setiastro.saspro.wavescale_hdr import WaveScaleHDRDialogPro
        return WaveScaleHDRDialogPro(stub, doc)
    if tool == "satchroma":
        from setiastro.saspro.satchroma_tool import SatChromaTool
        return SatChromaTool(dm, doc, parent=stub)
    if tool == "morphology":
        from setiastro.saspro.morphology import MorphologyDialogPro
        return MorphologyDialogPro(stub, doc)
    if tool == "fx":
        from setiastro.saspro.fx_module import FXDialog
        return FXDialog(stub, doc)
    if tool == "cosmetic_correction":
        from setiastro.saspro.cosmetic_correction import CosmeticCorrectionDialog
        return CosmeticCorrectionDialog(stub, doc)
    if tool == "convo":
        from setiastro.saspro.convo import ConvoDeconvoDialog
        return ConvoDeconvoDialog(dm, doc=doc)
    raise KeyError(tool)


TOOLS = ["clahe", "halo_b_gon", "remove_green", "wavescale_hdr", "satchroma", "morphology", "convo"]
# fx and cosmetic_correction have a get_preset() but no ToolSpec or CommandSpec yet: their headless
# defaults live inside their own headless functions. They join this list in their S3 batch.

# Disagreements on upstream dev today. Each line is a candidate bug (the dialog is right, R1).
# Fixing one: change the headless side, then delete its line here. Recorded 2026-12-12 on 853f1484.
KNOWN: dict[str, list[str]] = {t: [] for t in TOOLS}


@pytest.fixture(scope="module")
def env():
    from setiastro.saspro import process_cli
    app = process_cli._ensure_app()
    return app, process_cli._RunContext.doc_manager()


def _dialog_preset(tool, env):
    from setiastro.saspro import process_cli
    app, dm = env
    img = np.ascontiguousarray(np.moveaxis(_support.synthetic_rgb(), 0, -1))
    doc = dm.open_array(img, {}, f"defaults-{tool}")
    ctx = process_cli._RunContext(doc, quiet=True)
    stub = process_cli._make_main_stub(ctx)
    dlg = _build(tool, stub, doc, dm)
    try:
        app.processEvents()
        return dict(dlg.get_preset() or {})
    finally:
        # Let preview renders started by the dialog finish before tearing it down: deleting a
        # dialog whose QThreadPool still runs a job stalled the full run once (F-011).
        from PyQt6.QtCore import QThreadPool
        for pool in dlg.findChildren(QThreadPool):
            assert pool.waitForDone(30000), f"{tool}: a preview job did not finish in 30 s"
        app.processEvents()
        dlg.close()
        dlg.deleteLater()
        app.processEvents()


# Spellings that mean the same value in a dialog preset and in a spec.
SYNONYMS = {
    ("satchroma", "mode"): {0: "saturation", 1: "chroma"},
}


def _flat_curve(v) -> bool:
    """A hue curve whose multipliers are all 1.0: what the spec calls "flat"."""
    try:
        return all(abs(float(m) - 1.0) < 1e-9 for _, m in v)
    except Exception:
        return False


def _same(tool, key, a, b) -> bool:
    a = SYNONYMS.get((tool, key), {}).get(a, a) if not isinstance(a, (list, dict)) else a
    if b == "flat" and isinstance(a, (list, tuple)):
        return _flat_curve(a)
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(tool, key, x, y) for x, y in zip(a, b))
    return str(a).strip().lower() == str(b).strip().lower()


def _disagreements(tool, dlg_preset):
    """(disagreements, number of keys compared)."""
    from setiastro.saspro.ops.commands import get_spec
    from setiastro.saspro.ops.tool_registry import TOOLS as REG
    out, compared = [], 0
    sources = []
    if REG.get(tool) is not None:
        sources.append(("ToolSpec", [(p.key, p.default) for p in REG[tool].params]))
    if get_spec(tool) is not None:
        sources.append(("ops/commands.py", [(p.key, p.default) for p in get_spec(tool).presets]))
    for label, params in sources:
        for key, default in params:
            if key in dlg_preset and default is not None:
                compared += 1
                if not _same(tool, key, dlg_preset[key], default):
                    out.append(f"{tool}.{key}: dialog {dlg_preset[key]!r} vs {label} {default!r}")
    return out, compared


@pytest.mark.parametrize("tool", TOOLS)
def test_dialog_defaults_match_headless_defaults(env, tool):
    found, compared = _disagreements(tool, _dialog_preset(tool, env))
    assert compared, f"{tool}: the dialog preset shares no key with any spec, so nothing was checked"
    new = [d for d in found if d not in KNOWN[tool]]
    fixed = [d for d in KNOWN[tool] if d not in found]
    assert not new, f"{tool}: new default drift (the dialog is right, R1): {new}"
    assert not fixed, f"{tool}: fixed, remove from KNOWN: {fixed}"
