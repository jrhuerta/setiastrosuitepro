"""One path per tool (PLAN.md D15, S2.3b), inside the real main window.

argv: <result json path> [<npz path>]   (npz: every result image, to compare two checkouts)

For each tool in ops.tool_registry.ONE_PATH, each image kind and with or without a mask, the tool
runs from a fresh document through every entry point:
  apply   the tool's dialog, seeded with the preset, Apply clicked (the reference)
  drop    MainWindow._handle_command_drop({command_id, preset}, subwindow)
  replay  MainWindow.replay_last_action_on_base(subwindow) with _last_headless_command set
  script  ScriptContext(mw).run_command(tool, preset) on the active view
  cli     process_cli.TOOLS[tool].run(doc, preset, _RunContext) (no window: records nothing)
out["runs"][tool][kind][mask][path] = {"diff": max |image - apply image| or None, "undo": undo steps added,
"records": replay-list entries added, "dtype": the document's dtype before the run, "error": text}.
"""
import sys

import numpy as np

import _app_harness as H
import _support

DIALOG_WAIT = 1.0
RESULT, NPZ = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)   # H.run replaces sys.argv


def _dialog_banding_blaster(mw, doc, preset):
    from setiastro.saspro.banding_blaster import BandingBlasterDialog
    dlg = BandingBlasterDialog(mw, doc)
    dlg.seed_from_preset(preset)
    H.pump(seconds=DIALOG_WAIT)        # the preview measures the offsets Apply then reuses
    dlg._apply()
    return dlg


def _dialog_remove_green(mw, doc, preset):
    from setiastro.saspro.remove_green import RemoveGreenDialog
    dlg = RemoveGreenDialog(mw, doc, parent=mw)
    dlg.seed_from_preset(preset)
    dlg._apply()
    return dlg


def _dialog_texture_clarity(mw, doc, preset):
    from setiastro.saspro.texture_clarity import TextureClarityDialog
    dlg = TextureClarityDialog(mw, doc, parent=mw, preset=preset)
    dlg._apply()
    return dlg


def _dialog_wavescale_hdr(mw, doc, preset):
    from setiastro.saspro.wavescale_hdr import WaveScaleHDRDialogPro
    dlg = WaveScaleHDRDialogPro(mw, doc)
    dlg.apply_preset(preset)
    dlg._start_preview()                       # Apply uses the finished preview
    H.pump(lambda: dlg.btn_apply.isEnabled(), 30.0)
    dlg._apply_to_doc()
    return dlg


def _dialog_white_balance(mw, doc, preset):
    from setiastro.saspro.whitebalance import WhiteBalanceDialog
    dlg = WhiteBalanceDialog(mw, doc)
    dlg.type_combo.setCurrentIndex(dlg.type_combo.findData("Manual"))
    dlg.r_spin.setValue(preset["r_gain"])
    dlg.g_spin.setValue(preset["g_gain"])
    dlg.b_spin.setValue(preset["b_gain"])
    dlg._on_apply()
    return dlg


# tool -> (preset, dialog driver). A tool joins ONE_PATH with its entry here.
TOOLS = {
    "banding_blaster": ({"direction": "horizontal", "amount": 1.0, "protect_highlights": True, "sigma": 1.0},
                        _dialog_banding_blaster),
    "remove_green": ({"amount": 0.8, "mode": "avg", "preserve_lightness": True, "channel": "G"},
                     _dialog_remove_green),
    # values the dialog's sliders hold exactly (amounts /100, radii /10, threshold /1000)
    "texture_clarity": ({"t_amt": 0.3, "t_rad": 1.0, "u_amt": 0.5, "u_rad": 2.0, "u_thr": 0.0,
                         "c_amt": 0.4, "c_rad": 3.0, "mask_str": 0.6, "dh_amt": 0.2},
                        _dialog_texture_clarity),
    "wavescale_hdr": ({"n_scales": 5, "compression_factor": 1.5, "mask_gamma": 2.0, "amount": 0.8},
                      _dialog_wavescale_hdr),
    # manual gains: star detection on the synthetic frame is not the point here
    "white_balance": ({"mode": "manual", "r_gain": 1.2, "g_gain": 0.9, "b_gain": 1.1},
                      _dialog_white_balance),
}


def _base_rgb():
    a = np.moveaxis(_support.synthetic_rgb(), 0, -1).astype(np.float32)
    rows = (np.sin(np.arange(a.shape[0]) * 0.7) * 0.02).astype(np.float32)   # row banding to remove
    return np.clip(a + rows[:, None, None], 0.0, 1.0)


def kinds():
    a = _base_rgb()
    return {
        "uint8": (a * 255).round().astype(np.uint8),
        "uint16": (a * 65535).round().astype(np.uint16),
        "float": a,
        "float_gt1": a * 3.0,          # above 1, below 5: "clip" and "scale" read it differently
        "float_gt5": a * 20.0,         # above 5: "scale" divides by the maximum
        "mono_hw1": a[..., 1:2].copy(),
    }


def add_mask(doc):
    from setiastro.saspro.masks_core import MaskLayer
    h, w = doc.image.shape[:2]
    m = np.tile(np.linspace(0.0, 1.0, w, dtype=np.float32), (h, 1))
    doc.masks["m1"] = MaskLayer(id="m1", name="ramp", data=m)
    doc.active_mask_id = "m1"


def scenario(mw, out):
    from setiastro.saspro import process_cli
    from setiastro.saspro.ops.scripts import ScriptContext
    try:
        from setiastro.saspro.ops.tool_registry import ONE_PATH
    except ImportError:          # a checkout from before S2.3b: run the drivers' tools, for comparison
        ONE_PATH = frozenset(TOOLS) if NPZ else frozenset()
    images = {}
    dm = getattr(mw, "docman", None) or mw.doc_manager
    out["one_path"] = sorted(ONE_PATH)
    from setiastro.saspro.ops.tool_registry import TOOLS as SPECS
    import setiastro.saspro.tool_cores  # noqa: F401  (registers the specs)
    out["supports_mono"] = {t: bool(getattr(SPECS.get(t), "supports_mono", True)) for t in TOOLS}
    out["runs"] = {}

    def fresh(img, label, masked):
        doc = dm.open_array(np.array(img, copy=True), {}, label)
        if masked:
            add_mask(doc)
        H.pump(seconds=0.15)
        sw = mw._find_subwindow_for_doc(doc)
        if sw is not None:
            mw.mdi.setActiveSubWindow(sw)
            H.pump(seconds=0.05)
        return doc, sw

    def close_all():
        H.close_dialogs()
        for sw in list(mw.mdi.subWindowList()):
            sw.close()
        H.pump(seconds=0.15)

    for tool in sorted(ONE_PATH):
        if tool not in TOOLS:
            out["runs"][tool] = {"error": "no dialog driver in _one_path_app.TOOLS"}
            continue
        preset, dialog = TOOLS[tool]
        out["runs"][tool] = {}
        for kind, img in kinds().items():
            out["runs"][tool][kind] = {}
            refs = {}
            for masked in (False, True):
                cells = out["runs"][tool][kind]["mask" if masked else "none"] = {}
                ref = None
                for path in ("apply", "drop", "replay", "script", "cli"):
                    np.random.seed(0)
                    mw._headless_history = []
                    doc, sw = fresh(img, f"op-{tool}-{kind}-{path}", masked)
                    cell = cells[path] = {"dtype": str(np.asarray(doc.image).dtype)}
                    depth0 = len(doc.get_undo_stack())
                    try:
                        if path == "apply":
                            dialog(mw, doc, dict(preset))
                        elif path == "drop":
                            mw._handle_command_drop({"command_id": tool, "preset": dict(preset)}, sw)
                        elif path == "replay":
                            mw._last_headless_command = {"command_id": tool, "preset": dict(preset)}
                            mw.replay_last_action_on_base(sw)
                        elif path == "script":
                            ScriptContext(mw).run_command(tool, dict(preset))
                        else:
                            t = process_cli.TOOLS[tool]
                            t.run(doc, dict(preset), process_cli._RunContext(doc, quiet=True))
                        H.pump(lambda: len(doc.get_undo_stack()) > depth0, 10.0)
                    except Exception as e:  # noqa: BLE001
                        cell["error"] = f"{type(e).__name__}: {str(e).splitlines()[0][:100] if str(e) else ''}"
                    img_now = np.asarray(doc.image, np.float32)
                    images[f"{tool}/{kind}/{'mask' if masked else 'none'}/{path}"] = np.array(img_now, copy=True)
                    if path == "apply":
                        ref = np.array(img_now, copy=True)
                    cell["diff"] = (float(np.abs(img_now - ref).max())
                                    if ref is not None and img_now.shape == ref.shape else None)
                    cell["undo"] = len(doc.get_undo_stack()) - depth0
                    cell["records"] = len(getattr(mw, "_headless_history", None) or [])
                    close_all()
                refs[masked] = ref
                H.note(f"{tool}/{kind}/{'mask' if masked else 'none'}: {cells}")
            # The ramp mask must change the result, or "every path agrees" proves nothing about masks
            a, b = refs.get(False), refs.get(True)
            out["runs"][tool][kind]["mask_effect"] = (float(np.abs(a - b).max())
                                                     if a is not None and b is not None and a.shape == b.shape
                                                     else None)
    if NPZ:
        np.savez_compressed(NPZ, **images)


H.run(scenario, RESULT)
