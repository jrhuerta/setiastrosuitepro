# tests/tool_layer/test_cores_load_without_qt.py
"""
A core must load and run with PyQt6 unavailable: it is array math, not a widget.
Each tool runs in its own interpreter with every Qt import blocked.

STILL_NEEDS_QT lists the tools whose core still reaches Qt through an import of
its old dialog module. They are strict expected failures: fix one and its test
turns red until you delete it from this set, so the list can only shrink.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = str(Path(__file__).resolve().parents[2] / "src")

STILL_NEEDS_QT: set[str] = {
    "abe", "curves", "levels", "pedestal", "star_stretch", "white_balance",
    "wavescale_hdr", "wavescale_dark_enhance",
}

SCRIPT = r'''
import sys, traceback
class B:
    def find_spec(self, n, p=None, t=None):
        if n.split(".")[0] in ("PyQt6", "PyQt5", "PySide6"):
            st = [f for f in traceback.extract_stack() if "saspro" in f.filename]
            print("QT-IMPORT via", " | ".join(f"{f.filename.split('saspro/')[-1]}:{f.lineno}" for f in st[-4:]))
            raise ImportError("Qt blocked: " + n)
sys.meta_path.insert(0, B())
import numpy as np
from setiastro.saspro import tool_cores
from setiastro.saspro.ops.tool_registry import TOOLS, ToolContext
spec = TOOLS[__TOOL__]
rng = np.random.default_rng(0)
img = (0.02 + 0.01 * rng.random((96, 128, 3))).astype("float32")
if spec.needs_stars:
    yy, xx = np.mgrid[0:96, 0:128].astype("float32")
    for c, (dx, dy) in enumerate([(0, 0), (1.2, -.8), (-1., 1.5)]):
        for cx, cy in [(10 + 9*k, 8 + 7*(k*5 % 11)) for k in range(12)]:
            img[..., c] += 0.6 * np.exp(-((xx-cx-dx)**2 + (yy-cy-dy)**2) / 3.6)
out = spec.core(img, {}, ToolContext())
assert out is not None
print("OK")
'''


def _tool_ids():
    sys.path.insert(0, SRC)
    from setiastro.saspro import tool_cores  # noqa: F401
    from setiastro.saspro.ops.tool_registry import TOOLS
    return sorted(t.id for t in TOOLS.values() if t.migrated)


@pytest.mark.parametrize("tool", [
    pytest.param(t, marks=pytest.mark.xfail(strict=True, reason="core still imports its dialog module (Qt)"))
    if t in STILL_NEEDS_QT else t
    for t in _tool_ids()])
def test_core_runs_with_qt_blocked(tool):
    r = subprocess.run([sys.executable, "-c", SCRIPT.replace("__TOOL__", repr(tool))], capture_output=True, text=True,
                       env={**os.environ, "PYTHONPATH": SRC, "QT_QPA_PLATFORM": "offscreen"})
    assert r.stdout.strip().endswith("OK"), (r.stdout + r.stderr)[-500:]
