"""Undo/redo and .sas round trip inside the real main window (S4.1 groundwork). argv: <result json>

1. Open the synthetic frame; apply three edits through the headless path; record each image.
2. Undo twice, redo once: the image must match the recorded states, with the same step names.
3. Save a .sas with ProjectWriter, close the document, read it back with ProjectReader.
4. The restored document has the same image and undo depth, and undo still restores the earlier state.
"""
import os
import sys
from pathlib import Path

import numpy as np

import _app_harness as H
import _support

EDITS = [("levels", {"black": 0.01, "mid": 0.3, "white": 0.9}), ("curves", {"shape": "s_strong"}),
         ("stat_stretch", {})]


def scenario(mw, out):
    from setiastro.saspro import process_cli
    from setiastro.saspro.project_io import ProjectReader, ProjectWriter
    out["checks"] = {}

    def check(name, ok, detail=""):
        out["checks"][name] = {"ok": bool(ok), "detail": str(detail)[:300]}

    pump = lambda seconds=0.2: H.pump(seconds=seconds)  # noqa: E731
    dm = getattr(mw, "docman", None) or mw.doc_manager
    img0 = np.ascontiguousarray(np.moveaxis(_support.synthetic_rgb(), 0, -1)).astype(np.float32)
    doc = dm.open_array(img0.copy(), {}, "undo-sas")
    pump()
    states, names = [np.array(doc.image, copy=True)], []
    depth0 = len(doc.get_undo_stack())
    for tool, preset in EDITS:
        t = process_cli.TOOLS[tool]
        t.run(doc, process_cli.build_preset(t, preset, {p.key: None for p in t.params}),
              process_cli._RunContext(doc, quiet=True))
        states.append(np.array(doc.image, copy=True))
        names.append(doc.last_undo_name())
    check("three edits, three undo steps", len(doc.get_undo_stack()) - depth0 == 3, len(doc.get_undo_stack()) - depth0)
    check("each edit changed the image", all(not np.array_equal(a, b) for a, b in zip(states, states[1:])))

    doc.undo(); doc.undo()
    check("undo x2 restores state 1", np.array_equal(doc.image, states[1]))
    doc.redo()
    check("redo restores state 2", np.array_equal(doc.image, states[2]))
    check("one redo step left", doc.can_redo())

    path = Path(os.environ["SMOKE_TMP"]) / "round.sas"
    ProjectWriter.write(str(path), docs=[doc], shortcuts=None, mdi=getattr(mw, "mdi", None))
    check(".sas written", path.exists() and path.stat().st_size > 0, path.stat().st_size if path.exists() else 0)
    undo_depth = len(doc.get_undo_stack())
    sw = mw._find_subwindow_for_doc(doc)
    if sw is not None:
        sw.close()
    try:
        dm.close_document(doc)
    except Exception:  # noqa: BLE001
        pass
    pump(0.5)

    before = set(id(d) for d in dm.all_documents())
    ProjectReader(mw).read(str(path))
    pump(1.0)
    new = [d for d in dm.all_documents() if id(d) not in before and getattr(d, "image", None) is not None]
    check("project restored one document", len(new) == 1, len(new))
    if new:
        d = new[0]
        check("restored image equals saved image", d.image.shape == states[2].shape and
              float(np.abs(d.image - states[2]).max()) <= 1e-6)
        check("restored undo depth", len(d.get_undo_stack()) == undo_depth, (len(d.get_undo_stack()), undo_depth))
        ok = d.undo()
        check("undo after load restores state 1", ok and d.image.shape == states[1].shape and
              float(np.abs(d.image - states[1]).max()) <= 1e-6)
    out["step_names"] = names



H.run(scenario, sys.argv[1])
