"""Helper path vs generic run_core_on_document, same image, same preset."""
import sys, json, importlib, traceback
sys.path.insert(0, sys.argv[1])
import numpy as np
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
importlib.import_module("setiastro.saspro.tool_cores")
from setiastro.saspro.ops.tool_registry import TOOLS
from setiastro.saspro.ops.apply_result import run_core_on_document
from setiastro.saspro.ops.tool_context import ToolContext

class Layer:
    def __init__(s, data, opacity=1.0): s.data, s.opacity = data, opacity
class Doc:
    def __init__(s, img, mask=None, opacity=1.0):
        s.image = img.copy(); s.metadata = {}; s.edits = 0
        s.masks = {"m": Layer(mask, opacity)} if mask is not None else {}
        s.active_mask_id = "m" if mask is not None else None
    def apply_edit(s, img, metadata=None, step_name=None):
        s.image = np.asarray(img); s.edits += 1; s.step = step_name
class Main:
    def __init__(s): s.lines = []; s._last_headless_command = None
    def _log(s, m): s.lines.append(m)
    def remember_last_headless_command(s, **k): s._last_headless_command = k
    def _remember_last_headless_command(s, *a, **k): pass

rng = np.random.default_rng(3)
H, W = 96, 128
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
base = 0.08 + 0.25 * xx / W + 0.05 * np.sin(yy / 6) + rng.normal(0, 0.01, (H, W))
IMG = np.clip(np.stack([base * 1.05, base * 1.2, base * 0.9], -1), 0, 1).astype(np.float32)
for y, x in rng.integers(6, 90, size=(30, 2)):
    IMG[y - 1:y + 2, x - 1:x + 2] = np.minimum(1, IMG[y - 1:y + 2, x - 1:x + 2] + 0.5)
MASK = np.zeros((H, W), np.float32); MASK[:, : W // 2] = 1.0
HOT = IMG * 3.0  # a float image above 1 (max ~3), as after an unclipped op

def helper(tool, doc, preset):
    m = Main()
    if tool == "clahe":
        from setiastro.saspro.clahe import apply_clahe_to_doc; apply_clahe_to_doc(doc, preset)
    elif tool == "morphology":
        from setiastro.saspro.morphology import apply_morphology_to_doc; apply_morphology_to_doc(doc, preset)
    elif tool == "halo_b_gon":
        from setiastro.saspro.tool_cores.halo_b_gon import apply_halo_b_gon_to_doc; apply_halo_b_gon_to_doc(m, doc, preset)
    elif tool == "banding_blaster":
        from setiastro.saspro.tool_cores.banding_blaster import apply_banding_blaster_preset_to_doc; apply_banding_blaster_preset_to_doc(m, doc, preset)
    elif tool == "white_balance":
        from setiastro.saspro.whitebalance import apply_white_balance_to_doc; apply_white_balance_to_doc(doc, preset)
    elif tool == "background_neutral":
        from setiastro.saspro.backgroundneutral import apply_background_neutral_to_doc; apply_background_neutral_to_doc(doc, preset)
    elif tool == "remove_green":
        from setiastro.saspro.remove_green import apply_remove_green_preset_to_doc; apply_remove_green_preset_to_doc(m, doc, preset)
    elif tool == "levels":
        from setiastro.saspro.levels_preset import apply_levels_via_preset; apply_levels_via_preset(m, doc, preset)
    elif tool == "texture_clarity":
        from setiastro.saspro.texture_clarity import texture_clarity_headless
        texture_clarity_headless(doc, texture_amount=preset.get("t_amt", 0.0), clarity_amount=preset.get("c_amt", 0.0))
    elif tool == "satchroma":
        from setiastro.saspro.satchroma_preset import apply_satchroma_via_preset; apply_satchroma_via_preset(m, doc, preset)
    elif tool == "abe":
        from setiastro.saspro.abe_preset import apply_abe_via_preset; apply_abe_via_preset(m, doc, preset)
    return m

PRESETS = {"banding_blaster": {"amount": 1.0}, "texture_clarity": {"t_amt": 0.5, "c_amt": 0.5},
           "levels": {"black": 0.05, "mid": 0.4, "white": 0.9}, "white_balance": {"mode": "auto"},
           "remove_green": {"amount": 1.0}, "abe": {}}
CASES = {"no mask": (IMG, None, 1.0), "half mask": (IMG, MASK, 1.0),
         "half mask, opacity 0.5": (IMG, MASK, 0.5), "float max 3, no mask": (HOT, None, 1.0),
         "float max 10, no mask": (IMG * 10.0, None, 1.0)}
out = {}
for tool in ["clahe", "morphology", "halo_b_gon", "banding_blaster", "white_balance", "background_neutral",
             "remove_green", "levels", "texture_clarity", "satchroma", "abe"]:
    preset = PRESETS.get(tool, {})
    row = {}
    for name, (img, mask, op) in CASES.items():
        try:
            a = Doc(img, mask, op); helper(tool, a, dict(preset))
            b = Doc(img, mask, op)
            run_core_on_document(TOOLS[tool], b, dict(preset), ToolContext(), main=None)
            da, db = np.asarray(a.image, np.float32), np.asarray(b.image, np.float32)
            if da.shape != db.shape:
                row[name] = {"shape": [list(da.shape), list(db.shape)]}; continue
            d = np.abs(da - db)
            right = d[:, W // 2:] if d.ndim >= 2 else d
            row[name] = {"max": round(float(d.max()), 4), "pct": round(100 * float((d > 1e-3).mean()), 1),
                         "unmasked_half_pct": round(100 * float((right > 1e-3).mean()), 1),
                         "helper_max": round(float(da.max()), 3), "generic_max": round(float(db.max()), 3),
                         "edits": [a.edits, b.edits]}
        except Exception as e:
            row[name] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
    out[tool] = row
print(json.dumps(out, indent=1))
