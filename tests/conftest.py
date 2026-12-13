"""Point every suite at one SAS Pro checkout.

SASPRO_SRC is the checkout under test (default: the clean `upstream-dev` worktree next to this one).
The suites were written to live inside the repo and find the code at `<repo>/src`, so this file keeps
a `src` symlink at the root of refactor-hq that points into SASPRO_SRC. It also puts that path first
on sys.path and PYTHONPATH (for subprocess tests), and fails fast if `setiastro` is imported from
anywhere else, for example the editable install of the main checkout in .venv.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HQ = Path(__file__).resolve().parents[1]
SASPRO_SRC = Path(os.environ.get("SASPRO_SRC", HQ.parent / "upstream-dev")).resolve()
TARGET = SASPRO_SRC / "src"
if not (TARGET / "setiastro" / "saspro").is_dir():
    raise RuntimeError(f"SASPRO_SRC={SASPRO_SRC} is not a SAS Pro checkout (no src/setiastro/saspro)")

LINK = HQ / "src"

# One run at a time may own the link. A second run with another SASPRO_SRC used to re-point it under
# the first, whose subprocess tests then silently tested the wrong tree. Runs on the same target share.
import fcntl  # noqa: E402

_LOCK = open(HQ / ".src.lock", "a+")
try:
    fcntl.flock(_LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    if not (LINK.is_symlink() and LINK.resolve() == TARGET.resolve()):
        raise RuntimeError(f"another test run is using {LINK} -> {LINK.resolve()}; wait for it, "
                           f"or run this one ({TARGET}) after it")
else:
    if LINK.is_symlink() and LINK.resolve() != TARGET:
        LINK.unlink()
    if not LINK.exists():
        LINK.symlink_to(TARGET, target_is_directory=True)

# The real path, not the link: imports here and in subprocesses stay on this run's tree.
sys.path.insert(0, str(TARGET))
os.environ["PYTHONPATH"] = os.pathsep.join([str(TARGET), *filter(None, [os.environ.get("PYTHONPATH")])])
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import setiastro  # noqa: E402

_where = Path(setiastro.__file__).resolve()
if TARGET.resolve() not in _where.parents:
    raise RuntimeError(f"setiastro imported from {_where}, not from {TARGET}. Check PYTHONPATH / editable installs.")


def pytest_report_header(config):
    import subprocess
    try:
        sha = subprocess.run(["git", "-C", str(SASPRO_SRC), "rev-parse", "--short=8", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        sha = "?"
    return f"SASPRO_SRC: {SASPRO_SRC} @ {sha}"


# Suites for code that exists only in some checkouts (the Siril compatibility work is local, not upstream).
collect_ignore = [
    name for name, module in [
        ("test_siril_compat.py", "ops/siril_compat.py"),
        ("test_siril_environment.py", "ops/siril_environment.py"),
    ]
    if not (TARGET / "setiastro" / "saspro" / module).exists()
]


# ── tiers (PLAN.md §4.2) ─────────────────────────────────────────────────────
# fast  = everything not marked stage or heavy (budget < 60 s): `make fast`
# stage = the whole suite (budget 5–10 min): `make stage`
# Whole files that drive real dialogs or the real app, and every rgb_align case (5–16 s each), are stage.
STAGE_FILES = {
    "tests/tool_layer/test_dialog_apply_colour_group.py",
    "tests/tool_layer/test_dialog_apply_detail_group.py",
    "tests/tool_layer/test_dialog_apply_stretch_group.py",
    "tests/tool_layer/test_rgb_align_translation_and_metadata.py",
    "tests/characterization/test_process_tools.py",
    "tests/characterization/test_apply_contract.py",
}


def pytest_collection_modifyitems(config, items):
    import pytest
    for item in items:
        rel = Path(str(item.fspath)).resolve().relative_to(HQ).as_posix()
        if rel in STAGE_FILES or "rgb_align" in item.nodeid:
            item.add_marker(pytest.mark.stage)
