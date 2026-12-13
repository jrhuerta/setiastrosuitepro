"""Undo after loading an SASv2 project, and undo when a swap state will not load (S1.6).

a) LegacyProjectReader._coerce_legacy_stack built undo entries holding arrays where ImageDocument expects
   swap ids, so the first undo raised ValueError (`if not sid` on an array).
b) undo/redo popped the entry and deleted its swap state before checking that it loaded, so a failed load
   lost that history step for good.

Each check runs in a subprocess with TMPDIR set to a pytest folder, so the swap files never land in the
swap folder of a SAS Pro the user has open. xfail (not strict) until the fix merges upstream.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap

import pytest

S1_6 = pytest.mark.xfail(strict=False, reason="S1.6: arrays on the undo stack / delete before load check")

PRELUDE = textwrap.dedent("""
    import numpy as np
    from PyQt6.QtWidgets import QApplication
    app = QApplication([])
    from setiastro.saspro.doc_manager import ImageDocument
    from setiastro.saspro.project_io import LegacyProjectReader
    from setiastro.saspro import swap_manager
""")


def _run(tmp_path, body: str):
    env = {**os.environ, "TMPDIR": str(tmp_path), "QT_QPA_PLATFORM": "offscreen"}
    r = subprocess.run([sys.executable, "-c", PRELUDE + textwrap.dedent(body)],
                       capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout


@S1_6
def test_undo_after_sasv2_load_restores_the_image(tmp_path):
    out = _run(tmp_path, """
        before = np.full((4, 4), 0.25, np.float32)
        doc = ImageDocument(np.full((4, 4), 0.75, np.float32))
        doc._undo = LegacyProjectReader._coerce_legacy_stack(None, [(before, {}, "Stretch")])
        doc.undo()
        print(float(doc.image.mean()))
    """)
    assert out.strip().splitlines()[-1] == "0.25"


@S1_6
def test_failed_undo_keeps_the_history_step(tmp_path):
    out = _run(tmp_path, """
        doc = ImageDocument(np.full((4, 4), 0.5, np.float32))
        doc.apply_edit(np.full((4, 4), 0.75, np.float32), step_name="Edit")
        sm = swap_manager.get_swap_manager()
        deleted = []
        sm.load_state = lambda sid: None
        real_delete = sm.delete_state
        sm.delete_state = lambda sid: (deleted.append(sid), real_delete(sid))
        doc.undo()
        print(len(doc._undo), len(deleted))
    """)
    assert out.strip().splitlines()[-1] == "1 0"
