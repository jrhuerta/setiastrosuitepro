"""Undo/redo depth and order, and a .sas save → load → undo round trip, in the real app (stage tier).

This is the safety net for S4 (History and Document move out of ImageDocument) and for S1.6.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.stage
HERE = Path(__file__).parent


def test_undo_redo_and_project_round_trip(tmp_path):
    home = tmp_path / "home"
    for d in ("config", "data", "cache"):
        (home / d).mkdir(parents=True)
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache"),
           "QT_QPA_PLATFORM": "offscreen", "SASPRO_NEW_INSTANCE": "1",
           "SASPRO_INSTANCE": f"test{os.getpid()}", "SMOKE_TMP": str(tmp_path)}
    res = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, str(HERE / "_undo_project_app.py"), str(res)],
                          env=env, capture_output=True, text=True, timeout=400)
    assert res.exists(), f"no result (rc {proc.returncode}):\n{proc.stderr[-3000:]}"
    r = json.loads(res.read_text())
    assert "crash" not in r, r["crash"]
    failed = {k: v["detail"] for k, v in r["checks"].items() if not v["ok"]}
    assert not failed, failed
    assert len(r["checks"]) >= 10
