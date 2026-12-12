"""Shared boot for the stage tests that need the real SAS Pro main window.

`run(scenario, result_path)` starts SAS Pro offscreen in the --firstrun settings sandbox, waits for the
event loop, calls `scenario(mw, out)` (out is a dict), writes `out` as JSON and exits.

Until SASPRO_TEST_MODE exists upstream (S0.5), this does its work:
- network connections are refused and recorded in out["network_attempts"];
- QMessageBox.information/warning/critical/question return No and are recorded;
- widgets.action_prompt.ask_action (SAS Pro's own prompt, used in ~80 places) answers "close"
  when offered (the unsaved-changes prompt) and cancels otherwise; recorded in out["prompts"];
- any visible dialog (welcome, first-run, tip of the day) is rejected before the scenario runs.
"""
import faulthandler
import json
import os
import socket
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "characterization"))
faulthandler.dump_traceback_later(int(os.environ.get("HARNESS_TIMEOUT", "600")), exit=True)
T0 = time.perf_counter()
out: dict = {"network_attempts": [], "message_boxes": [], "prompts": [], "dialogs_closed": [], "events": []}


def note(msg):
    out["events"].append(f"{time.perf_counter() - T0:6.1f}s {msg}")


def _refuse(addr):
    out["network_attempts"].append(repr(addr)[:120])
    raise OSError("network disabled in stage tests")


_real_connect = socket.socket.connect
socket.socket.connect = lambda self, addr, *a: (_refuse(addr) if self.family in (socket.AF_INET, socket.AF_INET6)
                                                else _real_connect(self, addr, *a))
socket.create_connection = lambda addr, *a, **k: _refuse(addr)

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402

for _n in ("information", "warning", "critical", "question"):
    setattr(QMessageBox, _n, staticmethod(
        lambda *a, _n=_n, **k: (out["message_boxes"].append(f"{_n}: {str(a[2] if len(a) > 2 else '')[:100]}"),
                                QMessageBox.StandardButton.No)[1]))

import setiastro.saspro.widgets.action_prompt as _ap  # noqa: E402


def _ask_action(parent, title, text, actions, **k):
    keys = [getattr(a, "key", None) or (a[0] if isinstance(a, (tuple, list)) else None) for a in actions]
    choice = "close" if "close" in keys else None
    out["prompts"].append(f"{title}: {keys} -> {choice}")
    return choice


_ap.ask_action = _ask_action


def pump(cond=None, seconds=0.2):
    app = QApplication.instance()
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if cond is not None and cond():
            return True
        time.sleep(0.01)
    return cond() if cond is not None else True


def close_dialogs():
    for w in QApplication.instance().topLevelWidgets():
        if isinstance(w, QDialog) and w.isVisible():
            out["dialogs_closed"].append(f"{type(w).__name__}: {w.windowTitle()[:60]}")
            w.reject()


def main_window():
    return next((w for w in QApplication.instance().topLevelWidgets()
                 if type(w).__name__ == "AstroSuiteProMainWindow"), None)


def run(scenario, result_path, *, delay_ms=4000):
    def _write():
        with open(result_path, "w") as f:
            json.dump(out, f, indent=1, sort_keys=True)

    def _start():
        note("event loop entered; scenario starts")
        out["startup_seconds"] = round(time.perf_counter() - T0, 1)
        close_dialogs()
        try:
            scenario(main_window(), out)
        except Exception:  # noqa: BLE001
            out["crash"] = traceback.format_exc()[-2500:]
        note("scenario done")
        _write()
        os._exit(0)

    _real_exec = QApplication.exec
    QApplication.exec = lambda *a: (QTimer.singleShot(delay_ms, _start), _real_exec())[1]
    sys.argv = ["setiastrosuitepro", "--new-instance", "--firstrun"]
    from setiastro.saspro.gui_entry import main
    try:
        main(sys.argv, _skip_handoff=True)
    finally:
        out.setdefault("crash", "main() returned before the scenario ran")
        _write()
        os._exit(1)
