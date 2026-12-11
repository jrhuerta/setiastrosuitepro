# src/setiastro/saspro/tool_cores/wavescale_hdr.py
"""
WaveScale HDR as a function: float image in, float image out.

WaveScale HDR builds its own luminance mask (the "HDR Mask") and multiplies the
document's active mask into it, so the mask is an input of the core
(`tc.settings["mask"]`, 2-D float32 at the image size, or absent) and the
tool does not use apply_result's mask blend (`honors_mask=False`). The mask the
blend used is left in `tc.info["mask"]` for `--save-mask`.

Needs no widget and no QApplication.
"""
from __future__ import annotations

import numpy as np

from setiastro.saspro.ops.tool_registry import Param, ToolContext, ToolSpec, register

PARAMS = [
    Param("n_scales", "int", 5, "Number of wavelet scales.", min=2, max=10),
    Param("compression_factor", "float", 1.5, "Coarse-scale compression.", min=0.1, max=5.0),
    Param("mask_gamma", "float", 5.0, "Gamma on the luminance mask; higher confines the effect to the "
          "brightest areas.", min=0.1, max=10.0),
    Param("amount", "float", 1.0, "Mix with the original (1 = full effect).", min=0.0, max=1.0),
]


def resolve_params(preset: dict | None) -> dict:
    """The full parameter set a preset means, on the grid the dialog's sliders use."""
    from setiastro.saspro.wavescale_hdr_math import clamp_amount
    p = dict(preset or {})
    return {
        "n_scales": max(2, min(10, int(p.get("n_scales", 5)))),
        "compression_factor": int(max(10, min(500, round(float(p.get("compression_factor", 1.5)) * 100)))) / 100.0,
        "mask_gamma": int(max(10, min(1000, round(float(p.get("mask_gamma", 5.0)) * 100)))) / 100.0,
        "amount": clamp_amount(p.get("amount", 1.0)),
    }


def core(image: np.ndarray, preset: dict, tc: ToolContext) -> np.ndarray:
    from setiastro.saspro.wavescale_hdr_math import compute_wavescale_hdr, _B3, blend_amount
    p = resolve_params(preset)
    img = np.asarray(image, dtype=np.float32)
    if img.ndim == 2:
        rgb, mono_shape = np.repeat(img[:, :, None], 3, axis=2), img.shape
    elif img.ndim == 3 and img.shape[2] == 1:
        rgb, mono_shape = np.repeat(img, 3, axis=2), img.shape
    else:
        rgb, mono_shape = img[:, :, :3], None
    rgb = np.clip(rgb, 0.0, 1.0).astype(np.float32, copy=False)

    transformed, mask = compute_wavescale_hdr(
        rgb, p["n_scales"], p["compression_factor"], p["mask_gamma"], _B3)
    m_doc = tc.settings.get("mask")
    if m_doc is not None:
        mask = np.clip(mask * m_doc, 0.0, 1.0)
    m3 = np.repeat(mask[..., None], 3, axis=2)
    out = rgb * (1.0 - m3) + transformed * m3
    out = blend_amount(rgb, out.astype(np.float32, copy=False), p["amount"])

    if mono_shape is not None:
        out = np.mean(out, axis=2, dtype=np.float32)
        if len(mono_shape) == 3:
            out = out[:, :, None]
    tc.info["mask"] = np.asarray(mask, dtype=np.float32)
    return np.clip(out, 0.0, 1.0).astype(np.float32, copy=False)


core.resolve_params = resolve_params


def step_name(p: dict, masked: bool) -> str:
    return "WaveScale HDR"


def _run(doc, preset, ctx):
    """Command line and scripts: no dialog, thread or event loop; the HDR mask goes to ctx.masks."""
    from setiastro.saspro.wavescale_hdr_preset import apply_wavescale_hdr_to_doc
    apply_wavescale_hdr_to_doc(doc, preset, mask_out=getattr(ctx, "masks", None))


SPEC = register(ToolSpec(
    "wavescale_hdr", "WaveScale HDR",
    "compress bright structure across wavelet scales (HDR).",
    params=PARAMS, aliases=["hdr", "wavescalehdr"],
    mask="the luminance mask the HDR blend used (the app's HDR Mask window)",
    core=core, step_name=step_name, honors_mask=False, run=_run,
))
