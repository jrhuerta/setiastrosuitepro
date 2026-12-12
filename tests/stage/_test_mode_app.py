"""SASPRO_TEST_MODE=1 with no other help: no patches, no --firstrun. argv: <result json>

Opens an unsaved image, then quits. With the switch working there is no dialog to answer at any point
and the process exits by itself.
"""
import json
import os
import sys
import time

import numpy as np

RESULT = sys.argv[1]
out = {"visible_dialogs": [], "events": []}
T0 = time.perf_counter()

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication, QDialog  # noqa: E402


def write():
    with open(RESULT, "w") as f:
        json.dump(out, f, indent=1)


def dialogs():
    return [f"{type(w).__name__}: {w.windowTitle()[:50]}" for w in QApplication.instance().topLevelWidgets()
            if isinstance(w, QDialog) and w.isVisible()]


def step_open():
    out["visible_dialogs"] += dialogs()
    mw = next(w for w in QApplication.instance().topLevelWidgets() if type(w).__name__ == "AstroSuiteProMainWindow")
    dm = getattr(mw, "docman", None) or mw.doc_manager
    dm.open_array(np.full((32, 48, 3), 0.2, np.float32), {}, "unsaved")
    out["events"].append(f"{time.perf_counter() - T0:.1f}s opened unsaved image")
    QTimer.singleShot(1500, step_quit)


def step_quit():
    out["visible_dialogs"] += dialogs()
    out["events"].append(f"{time.perf_counter() - T0:.1f}s quit")
    write()
    QApplication.instance().closeAllWindows()
    QApplication.instance().quit()
    # A modal "Exit?" box would block here; the parent test sees the timeout.


_real_exec = QApplication.exec


def _exec(*a):
    QTimer.singleShot(5000, step_open)
    rc = _real_exec()
    out["exec_rc"] = rc
    out["events"].append(f"{time.perf_counter() - T0:.1f}s exec returned {rc}")
    write()
    return rc


QApplication.exec = _exec
sys.argv = ["setiastrosuitepro"]
from setiastro.saspro.gui_entry import main  # noqa: E402

try:
    main(sys.argv, _skip_handoff=True)
finally:
    write()
    os._exit(0)
