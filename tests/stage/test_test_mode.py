"""SASPRO_TEST_MODE (S0.5): the app starts and quits with nothing to answer, even with an unsaved image.

Skipped on checkouts that don't have setiastro/saspro/test_mode.py (upstream until Frank merges S0.5).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import setiastro.saspro as _pkg

pytestmark = [pytest.mark.stage,
              pytest.mark.skipif(not (Path(_pkg.__file__).parent / "test_mode.py").exists(),
                                 reason="checkout has no test_mode.py (S0.5 not merged)")]
HERE = Path(__file__).parent


def test_test_mode_needs_no_answers(tmp_path):
    home = tmp_path / "home"
    for d in ("config", "data", "cache"):
        (home / d).mkdir(parents=True)
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache"),
           "QT_QPA_PLATFORM": "offscreen", "SASPRO_TEST_MODE": "1"}
    env.pop("SASPRO_NEW_INSTANCE", None)
    res = tmp_path / "r.json"
    try:
        proc = subprocess.run([sys.executable, str(HERE / "_test_mode_app.py"), str(res)],
                              env=env, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        r = json.loads(res.read_text()) if res.exists() else {}
        pytest.fail(f"the app did not exit by itself (a dialog is waiting?): {r}")
    r = json.loads(res.read_text())
    assert r.get("visible_dialogs") == [], r
    assert r.get("exec_rc") == 0, (r, proc.stderr[-2000:])
