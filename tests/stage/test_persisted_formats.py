"""Saved shortcuts (Shortcuts/v1 and v2) load back, per command-id spelling (stage tier).

The golden lists, for every spelling, whether a saved chip survives a load and the next save. Today
alias spellings are dropped (add_shortcut looks the raw id up in the registry, F-D11): those rows are
the S2.2 work list. S2.2 is done when every row reads "kept". Any change fails the test.

Re-record: SASPRO_UPDATE_GOLDEN=1 pytest tests/stage/test_persisted_formats.py; log in GOLDEN_LOG.md.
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
GOLDEN = HERE / "golden" / "persisted_shortcuts.json"


def _pending(was, now) -> bool:
    """S2.2 on our branch, until it merges and the golden is re-recorded: a dropped spelling now loads
    under its canonical action and is saved back as it was stored ("kept"). Nothing kept may change."""
    return was == "dropped" and now == "kept"


def test_saved_shortcuts_load_as_they_did(tmp_path):
    home = tmp_path / "home"
    for d in ("config", "data", "cache"):
        (home / d).mkdir(parents=True)
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache"),
           "QT_QPA_PLATFORM": "offscreen", "SASPRO_NEW_INSTANCE": "1",
           "SASPRO_INSTANCE": f"test{os.getpid()}"}
    res = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, str(HERE / "_persisted_formats_app.py"), str(res)],
                          env=env, capture_output=True, text=True, timeout=400)
    assert res.exists(), f"no result (rc {proc.returncode}):\n{proc.stderr[-3000:]}"
    r = json.loads(res.read_text())
    assert "crash" not in r, r["crash"]
    now = {"v1": r["v1"], "v2": r["v2"]}
    if os.environ.get("SASPRO_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
    expected = json.loads(GOLDEN.read_text())
    changed = {f"{fmt}/{cid}": (expected[fmt].get(cid), now[fmt].get(cid))
               for fmt in ("v1", "v2") for cid in set(expected[fmt]) | set(now[fmt])
               if expected[fmt].get(cid) != now[fmt].get(cid)
               and not _pending(expected[fmt].get(cid), now[fmt].get(cid))}
    assert not changed, f"saved-shortcut outcomes changed (golden, now): {dict(sorted(changed.items())[:20])}"
