# src/setiastro/saspro/tool_cores/wavescale_hdr.py
"""
WaveScale HDR as a function: float image in, float image out.

WaveScale HDR builds its own luminance mask (the "HDR Mask") and multiplies the
document's active mask into it, so the mask is an input of the core
(`tc.settings["mask"]`, 2-D float32 at the image size, or absent; the runner
reads it by the shared rule, `mask_input=True`) and the tool does not use
apply_result's mask blend (`honors_mask=False`). The mask the blend used is
left in `tc.info["mask"]` for `--save-mask`.

`tc.info["full"]` with `tc.info["full_key"]`: the dialog's finished preview (the
masked result at Amount 1) and the (n_scales, compression_factor, mask_gamma) it
was computed with. When the key matches the preset, the core reuses it instead
of computing the transform again; Apply then costs only the Amount blend.

Needs no widget and no QApplication.
"""
from __future__ import annotations

import numpy as np

from setiastro.saspro.ops.tool_registry import Param, ToolContext, ToolSpec, register

from setiastro.saspro.tool_specs.wavescale_hdr import DECL, PARAMS   # noqa: E402  (the declaration; no heavy imports)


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

    key = (p["n_scales"], p["compression_factor"], p["mask_gamma"])
    full = tc.info.get("full") if tc.info.get("full_key") == key else None
    if full is None or full.shape != rgb.shape:
        transformed, mask = compute_wavescale_hdr(
            rgb, p["n_scales"], p["compression_factor"], p["mask_gamma"], _B3)
        m_doc = tc.settings.get("mask")
        if m_doc is not None:
            mask = np.clip(mask * m_doc, 0.0, 1.0)
        m3 = np.repeat(mask[..., None], 3, axis=2)
        full = (rgb * (1.0 - m3) + transformed * m3).astype(np.float32, copy=False)
        tc.info["mask"] = np.asarray(mask, dtype=np.float32)
    tc.info.pop("full", None)          # the preview buffer is not kept past the apply
    out = blend_amount(rgb, full, p["amount"])

    if mono_shape is not None:
        out = np.mean(out, axis=2, dtype=np.float32)
        if len(mono_shape) == 3:
            out = out[:, :, None]
    return np.clip(out, 0.0, 1.0).astype(np.float32, copy=False)


core.resolve_params = resolve_params


def step_name(p: dict, masked: bool) -> str:
    return "WaveScale HDR"


def apply_wavescale_hdr_to_doc(doc, preset: dict | None = None, mask_out: list | None = None,
                               main=None) -> bool:
    """
    Kept for callers outside the app: WaveScale HDR onto `doc` through the one path
    (run_core_on_document) that the dialog's Apply, drops, replay, scripts and the
    command line all take. Raises on failure. mask_out: a list to receive the mask
    the blend used (2-D float32, the dialog's "HDR Mask" window at full size).
    """
    from setiastro.saspro.ops.apply_result import run_core_on_document
    if getattr(doc, "image", None) is None:
        raise RuntimeError("Document has no image.")
    tc = ToolContext()
    done = run_core_on_document(SPEC, doc, dict(preset or {}), tc, main=main)
    if mask_out is not None and tc.info.get("mask") is not None:
        mask_out.append(tc.info["mask"])
    return done


SPEC = DECL.bind(core=core, step_name=step_name)
