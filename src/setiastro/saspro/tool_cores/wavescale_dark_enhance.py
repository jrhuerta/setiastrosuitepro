# src/setiastro/saspro/tool_cores/wavescale_dark_enhance.py
"""
WaveScale Dark Enhancer as a function: float image in, float image out.

Like WaveScale HDR it builds its own mask (the darkness mask) and multiplies the
document's active mask into it, so the mask is an input of the core
(`tc.settings["mask"]`, 2-D float32 at the image size, or absent) and the tool
does not use apply_result's mask blend (`honors_mask=False`). The darkness mask
the enhancement used is left in `tc.info["mask"]` for `--save-mask`.

Needs no widget and no QApplication.
"""
from __future__ import annotations

import numpy as np

from setiastro.saspro.ops.tool_registry import Param, ToolContext, ToolSpec, register

PARAMS = [
    Param("n_scales", "int", 6, "Number of wavelet scales.", min=2, max=10),
    Param("boost_factor", "float", 5.0, "Dark-structure boost.", min=0.1, max=10.0),
    Param("mask_gamma", "float", 1.0, "Gamma on the darkness mask.", min=0.1, max=10.0),
    Param("iterations", "int", 2, "Enhancement passes.", min=1, max=10),
    Param("amount", "float", 1.0, "Mix with the original (1 = full effect).", min=0.0, max=1.0),
]


def resolve_params(preset: dict | None) -> dict:
    """The full parameter set a preset means, clamped to the dialog's ranges."""
    from setiastro.saspro.wavescale_hdr_math import clamp_amount
    p = dict(preset or {})
    try:
        n_scales = int(np.clip(p.get("n_scales", 6), 2, 10))
        boost = float(np.clip(p.get("boost_factor", 5.0), 0.10, 10.00))
        mgamma = float(np.clip(p.get("mask_gamma", 1.0), 0.10, 10.00))
        iters = int(np.clip(p.get("iterations", 2), 1, 10))
    except Exception:
        n_scales = int(p.get("n_scales", 6))
        boost = float(p.get("boost_factor", 5.0))
        mgamma = float(p.get("mask_gamma", 1.0))
        iters = int(p.get("iterations", 2))
    # presets made before Amount existed have no key: full effect, as they ran then
    return {
        "n_scales": n_scales,
        "boost_factor": boost,
        "mask_gamma": mgamma,
        "iterations": iters,
        "amount": clamp_amount(p.get("amount", 1.0)),
    }


def core(image: np.ndarray, preset: dict, tc: ToolContext) -> np.ndarray:
    from setiastro.saspro.wavescale_dse_math import compute_wavescale_dse
    from setiastro.saspro.wavescale_hdr_math import blend_amount
    p = resolve_params(preset)
    base = np.asarray(image, dtype=np.float32)
    was_mono = False
    mono_shape = None
    if base.ndim == 2:
        was_mono = True
        mono_shape = base.shape
        img = np.repeat(base[:, :, None], 3, axis=2)
    elif base.ndim == 3 and base.shape[2] == 1:
        was_mono = True
        mono_shape = base.shape
        img = np.repeat(base, 3, axis=2)
    else:
        img = base[:, :, :3]
    img = np.clip(img, 0.0, 1.0).astype(np.float32, copy=False)

    doc_mask = tc.settings.get("mask")
    out, mask_used = compute_wavescale_dse(
        img,
        n_scales=p["n_scales"],
        boost_factor=p["boost_factor"],
        mask_gamma=p["mask_gamma"],
        iterations=p["iterations"],
        external_mask=doc_mask,
    )
    if doc_mask is not None:
        m3 = np.repeat(doc_mask[:, :, None], 3, axis=2).astype(np.float32)
        blended = img * (1.0 - m3) + out * m3
    else:
        blended = out
    blended = blend_amount(img, np.asarray(blended, dtype=np.float32), p["amount"])

    result = blended
    if was_mono:
        mono = np.mean(result, axis=2, dtype=np.float32)
        if mono_shape and len(mono_shape) == 3 and mono_shape[2] == 1:
            mono = mono[:, :, None]
        result = mono

    tc.info["mask"] = np.asarray(mask_used, dtype=np.float32)
    tc.info["dse"] = {"n_scales": p["n_scales"], "boost": p["boost_factor"],
                      "mask_gamma": p["mask_gamma"], "iterations": p["iterations"],
                      "masked": doc_mask is not None,
                      "mask_mean": float(np.mean(mask_used[::4, ::4], dtype=np.float64))}
    tc.info["was_mono"] = was_mono
    return np.clip(result, 0.0, 1.0).astype(np.float32, copy=False)


core.resolve_params = resolve_params


def step_name(p: dict, masked: bool) -> str:
    return "WaveScale Dark Enhance"


def describe(p: dict, tc: ToolContext, masked: bool) -> None:
    """Process-console lines for one Apply (the console lives with the dialog module)."""
    info = tc.info.get("dse")
    if info is None:
        return
    from setiastro.saspro.console_lines import _describe_dse
    _describe_dse(info, resolve_params(p)["amount"], bool(tc.info.get("was_mono")))


def _run(doc, preset, ctx):
    """Command line and scripts; the darkness mask goes to ctx.masks."""
    from setiastro.saspro.wavescalede_preset import run_wavescalede_via_preset
    run_wavescalede_via_preset(getattr(ctx, "main", None), preset, target_doc=doc,
                               mask_out=getattr(ctx, "masks", None))


SPEC = register(ToolSpec(
    "wavescale_dark_enhance", "WaveScale Dark Enhancer",
    "bring out dark structure (dust lanes, dark nebulae) across wavelet scales.",
    params=PARAMS,
    aliases=["dark_enhance", "wavescale_de", "wavescalede", "dse", "wavescaledarkenhance"],
    mask="the darkness mask the enhancement used (the app's mask window; with several "
         "iterations, the last pass's)",
    core=core, step_name=step_name, describe=describe, honors_mask=False, run=_run,
))
