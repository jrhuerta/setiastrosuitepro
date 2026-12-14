"""Run every migrated tool through every way it can start, inside the real main window.

argv: <result json path>

Paths (PLAN.md S2 exit criterion):
  cli     process_cli.TOOLS[tool].run on a document (the reference)
  drop    MainWindow._handle_command_drop({command_id, preset}, subwindow)   (a shortcut chip)
  replay  MainWindow.replay_last_action_on_base(subwindow) with _last_headless_command set
  script  ScriptContext(mw).run_command(tool, preset) on the active view
Each path starts from the same synthetic frame. The result per (tool, path) is "same", "differs <max>",
"no-edit", or "error <type>: <message>". test_path_matrix.py compares it with a golden.
out["records"][tool][path] counts the entries the path added to the replay list (Replay Last Action's
history, which History Explorer replays from): one edit should add exactly one.
"""
import sys

import numpy as np

import _app_harness as H
import _support

ATOL = 1e-5
SLOW = {"rgb_align"}


def frame():
    return np.ascontiguousarray(np.moveaxis(_support.synthetic_rgb(), 0, -1)).astype(np.float32)


def scenario(mw, out):
    from setiastro.saspro import process_cli, tool_cores
    from setiastro.saspro.ops.scripts import ScriptContext
    dm = getattr(mw, "docman", None) or mw.doc_manager
    out["tools"] = {}
    out["records"] = {}

    def fresh(label):
        doc = dm.open_array(frame(), {}, label)
        H.pump(seconds=0.2)
        sw = mw._find_subwindow_for_doc(doc)
        if sw is not None:
            mw.mdi.setActiveSubWindow(sw)
            H.pump(seconds=0.1)
        return doc, sw

    def close_all():
        for sw in list(mw.mdi.subWindowList()):
            sw.close()
        H.pump(seconds=0.2)

    for tool in sorted(tool_cores.TOOL_MODULES):
        wait = 30.0 if tool in SLOW else 15.0
        row = {}
        np.random.seed(0)
        ref_doc, _ = fresh(f"pm-{tool}-cli")
        try:
            t = process_cli.TOOLS[tool]
            t.run(ref_doc, process_cli.build_preset(t, {}, {p.key: None for p in t.params}),
                  process_cli._RunContext(ref_doc, quiet=True))
            ref = np.array(ref_doc.image, copy=True)
            row["cli"] = "reference"
        except Exception as e:  # noqa: BLE001
            row["cli"] = f"error {type(e).__name__}: {str(e)[:80]}"
            out["tools"][tool] = row
            close_all()
            continue

        recs = out["records"][tool] = {}
        for path in ("drop", "replay", "script"):
            np.random.seed(0)
            mw._headless_history = []
            doc, sw = fresh(f"pm-{tool}-{path}")
            depth0 = len(doc.get_undo_stack())
            n_boxes = len(out["message_boxes"])
            try:
                if path == "drop":
                    mw._handle_command_drop({"command_id": tool, "preset": {}}, sw)
                elif path == "replay":
                    mw._last_headless_command = {"command_id": tool, "preset": {}}
                    mw.replay_last_action_on_base(sw)
                else:
                    ScriptContext(mw).run_command(tool, {})
                if not H.pump(lambda: len(doc.get_undo_stack()) > depth0, wait):
                    box = out["message_boxes"][n_boxes:]
                    row[path] = "no-edit" + (f" ({box[0][:70]})" if box else "")
                else:
                    img = np.asarray(doc.image, np.float32)
                    d = float(np.abs(img - ref).max()) if img.shape == ref.shape else None
                    row[path] = ("same" if d is not None and d <= ATOL else
                                 f"differs {d:.2e}" if d is not None else f"differs shape {list(img.shape)}")
            except Exception as e:  # noqa: BLE001
                msg = str(e).splitlines()[0][:80] if str(e) else ""
                row[path] = f"error {type(e).__name__}: {msg}"
            recs[path] = len(getattr(mw, "_headless_history", None) or [])
            H.close_dialogs()
        out["tools"][tool] = row
        H.note(f"{tool}: {row}")
        close_all()


H.run(scenario, sys.argv[1])
