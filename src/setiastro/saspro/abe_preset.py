#saspro/abe_preset.py
from __future__ import annotations
import os
import numpy as np

from .abe import abe_run  # core engine
from .abe_multiscale_gradient import multiscale_gradient_correct

# ---------- mask helpers (match ABEDialog semantics) ----------
def _active_mask_layer(doc):
    mid = getattr(doc, "active_mask_id", None)
    if not mid: return None, None, None
    layer = getattr(doc, "masks", {}).get(mid)
    if layer is None: return None, None, None
    m = np.asarray(getattr(layer, "data", None))
    if m is None or m.size == 0: return None, None, None
    m = m.astype(np.float32, copy=False)
    if m.dtype.kind in "ui":
        m /= float(np.iinfo(m.dtype).max)
    else:
        mx = float(m.max()) if m.size else 1.0
        if mx > 1.0: m /= mx
    return np.clip(m, 0.0, 1.0), mid, getattr(layer, "name", "Mask")

def _resample_mask(mask: np.ndarray, out_hw: tuple[int,int]) -> np.ndarray:
    mh, mw = mask.shape[:2]
    th, tw = out_hw
    if (mh, mw) == (th, tw): return mask
    yi = np.linspace(0, mh - 1, th).astype(np.int32)
    xi = np.linspace(0, mw - 1, tw).astype(np.int32)
    return mask[yi][:, xi]

def _blend_with_mask_float(processed: np.ndarray, src: np.ndarray, doc) -> np.ndarray:
    mask, _mid, _mname = _active_mask_layer(doc)
    if mask is None:
        return processed
    out = processed.astype(np.float32, copy=False)
    s   = src.astype(np.float32, copy=False)

    m = _resample_mask(mask, out.shape[:2])
    # reconcile channels
    if out.ndim == 2 and s.ndim == 3:
        out = out[..., None]
    if s.ndim == 2 and out.ndim == 3:
        s = s[..., None]
    if out.ndim == 3 and out.shape[2] == 3 and m.ndim == 2:
        m = m[..., None]
    blended = (m * out + (1.0 - m) * s).astype(np.float32, copy=False)
    if blended.ndim == 3 and blended.shape[2] == 1:
        blended = blended[..., 0]
    return np.clip(blended, 0.0, 1.0)

# ---------- I/O helpers ----------
def _doc_image_float01(doc) -> np.ndarray | None:
    img = getattr(doc, "image", None)
    if img is None:
        return None
    arr = np.asarray(img)
    if arr.dtype.kind in "ui":
        return (arr.astype(np.float32) / np.iinfo(arr.dtype).max).clip(0.0, 1.0)
    return np.clip(arr.astype(np.float32, copy=False), 0.0, 1.0)


# ---------- multiscale preset parsing (lives with the core) ----------
from setiastro.saspro.tool_cores.abe import parse_multiscale_preset as _parse_multiscale_preset  # noqa: E402


# ---------- headless apply (NO EXCLUSION AREA) ----------
def apply_abe_via_preset(main_window, doc, preset: dict | None = None):
    """
    Run ABE headlessly (no exclusion polygons; exclusion_mask=None) using preset params.
    Blends with the active mask layer (m*out + (1-m)*src) before committing.

    Optionally runs the multiscale multiplicative-gradient refinement as a
    second stage (mirrors ABEDialog._run_abe). Headless has no exclusion
    polygon, so there is no galaxy-protection composite: a dropped preset
    flattens the whole frame.

    The work is tool_cores.abe: the array core plus its thin adapter.
    """
    from setiastro.saspro.tool_cores.abe import run_on_document
    run_on_document(main_window, doc, preset)


# ---------- open dialog seeded from preset ----------
def open_abe_with_preset(main_window, preset: dict | None = None):
    dm = getattr(main_window, "doc_manager", getattr(main_window, "docman", None))
    doc = dm.get_active_document() if (dm and hasattr(dm, "get_active_document")) else getattr(dm, "active_document", None)
    if doc is None:
        return
    from .abe import ABEDialog
    dlg = ABEDialog(main_window, doc)
    p = dict(preset or {})
    try:
        dlg.sp_degree.setValue(int(np.clip(p.get("degree", 2), 0, 6)))   # allow 0 (RBF-only)
        dlg.sp_samples.setValue(int(np.clip(p.get("samples", 120), 20, 100000)))
        dlg.sp_seed.setValue(int(np.clip(p.get("seed", 42), -1, 99999)))
        dlg.sp_down.setValue(int(np.clip(p.get("downsample", 6), 1, 64)))
        dlg.sp_patch.setValue(int(np.clip(p.get("patch", 15), 5, 151)))
        dlg.chk_use_rbf.setChecked(bool(p.get("rbf", True)))
        dlg.sp_rbf.setValue(int(np.clip(float(p.get("rbf_smooth", 1.0)) * 100.0, 0, 100000)))

        # correction mode
        _mode = str(p.get("correction_mode", "subtract")).lower()
        dlg.radio_divide.setChecked(_mode == "divide")
        dlg.radio_subtract.setChecked(_mode != "divide")
        # polygons intentionally untouched (== none)

        # Multiscale refinement — seed the widgets if the preset carries them
        # and the dialog has the controls (guards against older builds).
        _ms = p.get("multiscale", None)
        if _ms is not None and hasattr(dlg, "chk_ms_enable"):
            dlg.chk_ms_enable.setChecked(bool(_ms.get("enabled", False)))
            dlg.chk_ms_darkstar.setChecked(bool(_ms.get("darkstar", True)))
            dlg.sp_ms_band_lo.setValue(int(np.clip(_ms.get("band_lo", 6), 0, 11)))
            dlg.sp_ms_band_hi.setValue(int(np.clip(_ms.get("band_hi", 8), 0, 11)))
            dlg.chk_ms_residual.setChecked(bool(_ms.get("include_residual", False)))
            dlg.sp_ms_strength.setValue(int(np.clip(float(_ms.get("strength", 1.0)) * 100.0, 0, 100)))
            dlg.sp_ms_protect.setValue(float(np.clip(_ms.get("protect_k", 3.0), 1.0, 5.0)))
            if hasattr(dlg, "sp_ms_smooth"):
                dlg.sp_ms_smooth.setValue(int(np.clip(_ms.get("smooth_px", 2), 0, 10)))
            if hasattr(dlg, "sp_ms_feather"):
                dlg.sp_ms_feather.setValue(int(np.clip(_ms.get("feather_pct", 10), 0, 50)))
            if hasattr(dlg, "sp_ms_sigblur"):
                dlg.sp_ms_sigblur.setValue(int(np.clip(_ms.get("sigblur_px", 8), 0, 50)))
    except Exception:
        pass

    # Manual sample points — stage as PENDING in its OWN try so a hiccup in the
    # param-setting block above can never skip it. The dialog seeds these as the
    # final step of its deferred showEvent, after the base pixmap is built.
    try:
        _mp = p.get("manual_points", None)
        _log = getattr(main_window, "_log", None)
        if _mp is not None and len(_mp) > 0:
            dlg._pending_manual_points = list(_mp)
            if callable(_log):
                _log(f"[ABE] open_with_preset: staged {len(_mp)} manual point(s) for seeding")
        elif callable(_log):
            _log("[ABE] open_with_preset: preset carried no manual points")
    except Exception:
        pass

    dlg.show(); dlg.raise_(); dlg.activateWindow()