"""Launch the real SAS Pro offscreen, open a FITS file, quit. Run by test_app_smoke.py in a subprocess.

argv: <fits path> <result json path>

Until S0.5 lands upstream (SASPRO_TEST_MODE), this script does what that switch would do: it uses the
--firstrun settings sandbox, refuses network connections (and records the attempts), closes any
dialog that opens (welcome, first-run, tip of the day), and turns off the exit confirmation.
"""
import faulthandler
import json
import os
import socket
import sys
import time

T0 = time.perf_counter()
FITS, RESULT = sys.argv[1], sys.argv[2]
faulthandler.dump_traceback_later(150, exit=True)
result = {"network_attempts": [], "dialogs_closed": [], "events": []}


def note(msg):
    result["events"].append(f"{time.perf_counter() - T0:5.1f}s {msg}")


def _refuse(addr):
    result["network_attempts"].append(repr(addr)[:120])
    raise OSError("network disabled in the smoke test")


_real_connect = socket.socket.connect


def _connect(self, addr, *a):
    if self.family in (socket.AF_INET, socket.AF_INET6):
        _refuse(addr)
    return _real_connect(self, addr, *a)


socket.socket.connect = _connect
socket.create_connection = lambda addr, *a, **k: _refuse(addr)

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402

for _name in ("information", "warning", "critical", "question"):
    setattr(QMessageBox, _name, staticmethod(
        lambda *a, _n=_name, **k: (result["dialogs_closed"].append(f"QMessageBox.{_n}: {str(a[2] if len(a) > 2 else '')[:80]}"),
                                   QMessageBox.StandardButton.No)[1]))


def _main_window():
    for w in QApplication.instance().topLevelWidgets():
        if type(w).__name__ == "AstroSuiteProMainWindow":
            return w
    return None


def _close_dialogs():
    for w in QApplication.instance().topLevelWidgets():
        if isinstance(w, QDialog) and w.isVisible():
            result["dialogs_closed"].append(f"{type(w).__name__}: {w.windowTitle()[:60]}")
            w.reject()


def _open_and_check():
    _close_dialogs()
    mw = _main_window()
    result["main_window"] = mw is not None
    if mw is None:
        return
    dm = getattr(mw, "docman", None) or getattr(mw, "doc_manager", None)
    n0 = len(dm.all_documents()) if hasattr(dm, "all_documents") else None
    doc = dm.open_path(FITS)
    QApplication.instance().processEvents()
    result["opened"] = doc is not None
    if doc is not None:
        img = getattr(doc, "image", None)
        result["image_shape"] = list(getattr(img, "shape", []))
    if n0 is not None:
        result["documents_after_open"] = len(dm.all_documents()) - n0
    note("opened file")


def _quit():
    _close_dialogs()
    mw = _main_window()
    if mw is not None:
        try:
            mw.settings.setValue("ui/confirm_exit", False)
        except Exception as e:  # noqa: BLE001
            note(f"could not turn off confirm_exit: {e}")
    app = QApplication.instance()
    app.closeAllWindows()
    app.quit()
    note("quit requested")
    QTimer.singleShot(5000, lambda: (note("quit blocked; forced exit"), _write(), os._exit(3)))


_real_exec = QApplication.exec


def _exec(*a):
    note("event loop entered")
    result["startup_seconds"] = round(time.perf_counter() - T0, 1)
    QTimer.singleShot(3000, _close_dialogs)
    QTimer.singleShot(5000, _open_and_check)
    QTimer.singleShot(8000, _quit)
    rc = _real_exec()
    note(f"exec returned {rc}")
    result["exec_rc"] = rc
    return rc


def _write():
    with open(RESULT, "w") as f:
        json.dump(result, f, indent=1)


QApplication.exec = _exec
sys.argv = ["setiastrosuitepro", "--new-instance", "--firstrun"]
from setiastro.saspro.gui_entry import main  # noqa: E402

try:
    rc = main(sys.argv, _skip_handoff=True)
    result["main_rc"] = rc
except SystemExit as e:
    result["main_rc"] = e.code
result["total_seconds"] = round(time.perf_counter() - T0, 1)
_write()
os._exit(0)
