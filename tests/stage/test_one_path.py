"""One path per tool (stage tier; PLAN.md D15, S2.3b).

A tool in ops.tool_registry.ONE_PATH gives the same pixels through its dialog's Apply, a shortcut drop,
Replay, a script and the command line, for every image kind, with and without a mask. Every edit is one
undo step; every path that has the window records one replay entry (the command line has no window and
records none). _one_path_app.py does the runs.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.stage,
              pytest.mark.xfail(strict=False, reason="S2.3b: tool_registry.ONE_PATH not upstream yet")]

HERE = Path(__file__).parent
ATOL = 1e-6
RECORDS = {"apply": 1, "drop": 1, "replay": 1, "script": 1, "cli": 0}


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("one_path")
    home = tmp_path / "home"
    for d in ("config", "data", "cache"):
        (home / d).mkdir(parents=True)
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache"),
           "QT_QPA_PLATFORM": "offscreen", "SASPRO_NEW_INSTANCE": "1",
           "SASPRO_INSTANCE": f"test{os.getpid()}"}
    res = tmp_path / "one_path.json"
    proc = subprocess.run([sys.executable, str(HERE / "_one_path_app.py"), str(res)],
                          env=env, capture_output=True, text=True, timeout=900)
    assert res.exists(), f"no result (rc {proc.returncode}):\n{proc.stderr[-3000:]}"
    r = json.loads(res.read_text())
    assert "crash" not in r, r["crash"]
    assert r["one_path"], "ONE_PATH is empty"
    return r


def _refused(r, tool, kind) -> bool:
    """A colour-only tool on a mono image: no path edits it (the dialog says why, a drop or
    a script reports it, the command line fails)."""
    return kind.startswith("mono") and not r.get("supports_mono", {}).get(tool, True)


def _cells(r):
    """(key, path, cell, edits): edits is False where every path must leave the image alone."""
    for tool, kinds in r["runs"].items():
        assert "error" not in kinds, f"{tool}: {kinds['error']}"
        for kind, masks in kinds.items():
            for mask, paths in masks.items():
                if mask == "mask_effect":
                    continue
                for path, cell in paths.items():
                    yield f"{tool}/{kind}/{mask}/{path}", path, cell, not _refused(r, tool, kind)


def test_every_entry_point_gives_the_dialog_result(runs):
    bad = {k: c for k, path, c, edits in _cells(runs)
           if (c.get("error") and edits) or c.get("diff") is None or c["diff"] > ATOL}
    assert not bad, f"differs from the dialog's Apply: {json.dumps(bad, indent=1)[:4000]}"


def test_every_entry_point_is_one_undo_step(runs):
    bad = {k: c["undo"] for k, path, c, edits in _cells(runs) if c.get("undo") != int(edits)}
    assert not bad, f"undo steps per run (want 1, or 0 on an image the tool refuses): {bad}"


def test_every_entry_point_records_replay_once(runs):
    bad = {k: (c.get("records"), RECORDS[path] if edits else 0) for k, path, c, edits in _cells(runs)
           if c.get("records") != (RECORDS[path] if edits else 0)}
    assert not bad, f"replay entries per run (now, want): {bad}"


def test_the_mask_changes_the_result(runs):
    """Otherwise agreement across paths would say nothing about the mask."""
    flat = {f"{t}/{k}": v.get("mask_effect") for t, kinds in runs["runs"].items()
            for k, v in kinds.items() if isinstance(v, dict) and not _refused(runs, t, k)}
    bad = {k: e for k, e in flat.items() if not e or e <= 1e-4}
    assert not bad, f"masked and unmasked Apply agree (mask ignored?): {bad}"
