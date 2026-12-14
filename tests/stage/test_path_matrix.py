"""Path matrix (stage tier): each migrated tool, default preset, through cli / drop / replay / script.

The golden records today's outcome per (tool, path), including today's divergences, which are the
work list for S2: "same" everywhere is the S2 exit criterion. Any change fails the test:
- a cell that became "same" means S2 (or Frank) fixed a path: re-record and log it;
- a cell that stopped being "same" is a regression.

Re-record: SASPRO_UPDATE_GOLDEN=1 pytest tests/stage/test_path_matrix.py, then log in GOLDEN_LOG.md.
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
GOLDEN = HERE / "golden" / "path_matrix.json"


def _bucket(cell: str) -> str:
    """Compare categories, not exact float noise: 'differs 3.1e-02' → 'differs'."""
    return cell.split(" ", 1)[0] if cell.startswith(("differs", "error")) else cell


def _pending(was, now) -> bool:
    """S2 on our branch, until it merges and the golden is re-recorded: a path that erred or made no edit
    now gives the reference result (S2.3 registry-first drop/replay, S2.5 scripts). Nothing "same" moves."""
    return was in ("error", "no-edit") and now == "same"


@pytest.fixture(scope="module")
def matrix(tmp_path_factory):
    """Run the app once for both tests."""
    tmp_path = tmp_path_factory.mktemp("path_matrix")
    home = tmp_path / "home"
    for d in ("config", "data", "cache"):
        (home / d).mkdir(parents=True)
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache"),
           "QT_QPA_PLATFORM": "offscreen", "SASPRO_NEW_INSTANCE": "1",
           "SASPRO_INSTANCE": f"test{os.getpid()}"}
    res = tmp_path / "matrix.json"
    proc = subprocess.run([sys.executable, str(HERE / "_path_matrix_app.py"), str(res)],
                          env=env, capture_output=True, text=True, timeout=900)
    assert res.exists(), f"no result (rc {proc.returncode}):\n{proc.stderr[-3000:]}"
    r = json.loads(res.read_text())
    assert "crash" not in r, r["crash"]
    return r


def test_every_path_gives_what_it_gave(matrix):
    r = matrix
    now = {tool: {p: _bucket(c) for p, c in row.items()} for tool, row in r["tools"].items()}
    if os.environ.get("SASPRO_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(json.dumps({"buckets": now, "detail": r["tools"]}, indent=1, sort_keys=True) + "\n")
    expected = json.loads(GOLDEN.read_text())["buckets"]
    changed = {f"{t}/{p}": (expected.get(t, {}).get(p), now.get(t, {}).get(p))
               for t in set(expected) | set(now) for p in set(expected.get(t, {})) | set(now.get(t, {}))
               if expected.get(t, {}).get(p) != now.get(t, {}).get(p)
               and not _pending(expected.get(t, {}).get(p), now.get(t, {}).get(p))}
    assert not changed, f"path outcomes changed (golden, now): {changed}\ndetail: {json.dumps(r['tools'])[:3000]}"


S2_3A = pytest.mark.xfail(strict=False, reason="S2.3a: one replay record per edit, not upstream yet")


@S2_3A
def test_every_edit_records_replay_once(matrix):
    """Each path that edits the image adds exactly one entry to the replay list (S2.3a).

    Before S2.3a some paths wrote only the "last action" slot (0 entries: History Explorer cannot
    replay them) and some recorded twice (the drop branch after the tool's own record).
    S2.3a removed every double. The paths still at 0 (replay and script for most tools; the drops
    of Background Neutralization, Curves, Star Stretch, Texture & Clarity) record once when each
    tool moves onto the runner (S2.3b), so this stays xfail until then."""
    r = matrix
    wrong = {f"{t}/{p}": n for t, row in r["records"].items() for p, n in row.items()
             if not r["tools"][t][p].startswith(("no-edit", "error")) and n != 1}
    assert not wrong, f"replay entries per edit (want 1): {wrong}"
