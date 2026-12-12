"""App smoke (stage tier): the real SAS Pro starts offscreen, opens a FITS file and quits.

It runs in a subprocess with its own HOME and XDG folders and the --firstrun settings sandbox, so it
never reads or writes the user's settings, recent files or logs. Network connections are refused and
recorded; the test reports them but does not fail on them (S0.5 asks Frank for a switch that skips
the update and model checks).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.stage

HERE = Path(__file__).parent


def test_app_starts_opens_a_fits_and_quits(tmp_path):
    from astropy.io import fits
    frame = tmp_path / "frame.fits"
    fits.PrimaryHDU((np.random.default_rng(0).random((3, 64, 80)) * 0.5).astype(np.float32)).writeto(frame)
    home = tmp_path / "home"
    for d in ("config", "data", "cache"):
        (home / d).mkdir(parents=True)
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache"),
           "QT_QPA_PLATFORM": "offscreen", "SASPRO_NEW_INSTANCE": "1",
           "SASPRO_INSTANCE": f"test{os.getpid()}"}
    out = tmp_path / "result.json"
    proc = subprocess.run([sys.executable, str(HERE / "_smoke_app.py"), str(frame), str(out)],
                          env=env, capture_output=True, text=True, timeout=200)
    assert out.exists(), f"no result (rc {proc.returncode}):\n{proc.stderr[-3000:]}"
    r = json.loads(out.read_text())
    print(json.dumps(r, indent=1))
    assert r.get("main_window"), r
    assert r.get("opened"), r
    assert r.get("image_shape", [])[:2] == [64, 80], r
    assert proc.returncode == 0, f"exit {proc.returncode}; events {r['events']}"
    assert r.get("startup_seconds", 999) < 60, r
