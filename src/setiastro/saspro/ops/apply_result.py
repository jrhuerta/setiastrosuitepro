# src/setiastro/saspro/ops/apply_result.py
"""
The one step that turns a core's output into an edit of a document: read the
source, blend the active mask, name the undo step, apply, describe. Before this
every dialog did it its own way (ten different mask-blend helpers).
"""
from __future__ import annotations

import numpy as np

from setiastro.saspro.ops.tool_registry import ToolContext, ToolSpec


def source_float(src) -> np.ndarray | None:
    """float32 [0,1]-ish copy of a document image (what every core is given)."""
    src = np.asarray(src)
    if src is None or src.size == 0:
        return None
    if np.issubdtype(src.dtype, np.integer):
        scale = 65535.0 if src.dtype.itemsize >= 2 else 255.0
        return (src.astype(np.float32) / scale).clip(0, 1)
    f = src.astype(np.float32)
    mx = float(f.max()) if f.size else 1.0
    if mx > 5.0:
        f = f / mx
    return f


def active_mask_array(doc) -> np.ndarray | None:
    """The document's active mask as HxW float32 in [0, 1], opacity applied; or None."""
    try:
        mid = getattr(doc, "active_mask_id", None)
        if not mid:
            return None
        layer = getattr(doc, "masks", {}).get(mid)
        if layer is None:
            return None
        m = np.asarray(getattr(layer, "data", None))
        if m is None or m.size == 0:
            return None
        if m.ndim == 3 and m.shape[2] == 1:
            m = m[..., 0]
        elif m.ndim == 3:
            m = (0.2126 * m[..., 0] + 0.7152 * m[..., 1] + 0.0722 * m[..., 2])
        orig = m
        if orig.dtype.kind in "ui":
            m = orig.astype(np.float32) / float(np.iinfo(orig.dtype).max)
        else:
            m = orig.astype(np.float32, copy=False)
        m = np.clip(m, 0.0, 1.0)
        th, tw = doc.image.shape[:2]
        sh, sw = m.shape[:2]
        if (sh, sw) != (th, tw):
            yi = (np.linspace(0, sh - 1, th)).astype(np.int32)
            xi = (np.linspace(0, sw - 1, tw)).astype(np.int32)
            m = m[yi][:, xi]
        opacity = float(getattr(layer, "opacity", 1.0) or 1.0)
        if opacity < 1.0:
            m *= opacity
        return m
    except Exception:
        return None


def blend_with_mask_array(base: np.ndarray, out: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """out where the mask is 1, base where it is 0."""
    m = mask[..., None] if (out.ndim == 3 and out.shape[2] == 3) else mask
    return base * (1.0 - m) + out * m


def apply_result(doc, out: np.ndarray, *, spec: ToolSpec, params: dict,
                 base: np.ndarray | None = None, mask: np.ndarray | None = None,
                 tc: ToolContext | None = None, main=None, masked: bool | None = None,
                 record_replay: bool = True, step: str | None = None,
                 extra_meta: dict | None = None) -> None:
    """
    Commit a core's output to `doc` as ONE undo step.

    `base` is the unedited float image the mask blends back toward; `mask` is
    the active mask (None for no mask). `step` overrides the spec's undo label and
    `extra_meta` adds metadata keys, for a caller whose old edit differed. A mono document gets a 2-D result even
    if the core returned three channels.
    """
    if mask is not None and out is not None and base is not None:
        out = blend_with_mask_array(base.astype(np.float32, copy=False), out, mask)
    if out.ndim == 3 and out.shape[2] == 3 and (doc.image.ndim == 2 or doc.image.shape[-1] == 1):
        out = out[..., 0]
    if masked is None:
        masked = mask is not None
    if step is None:
        step = spec.step_name(params, masked) if spec.step_name else spec.name
    # The three standard keys first; metadata a tool always recorded (bit depth, mask
    # bookkeeping, ...) is added on top, and may set its own value where the old edit did.
    meta = {"step_name": step, "command_id": spec.id, "preset": dict(params)}
    meta.update((tc.info.get("extra_metadata") if tc is not None else None) or {})
    if spec.extra_meta is not None:
        meta.update(spec.extra_meta(params, masked, out))
    if spec.extra_metadata is not None:
        meta.update(spec.extra_metadata(params, masked, out, tc))
    if extra_meta:
        meta.update(extra_meta)
    doc.apply_edit(
        out.astype(np.float32, copy=False),
        metadata=meta,
        step_name=(tc.info.get("undo_name") if tc is not None else None) or step,
    )
    if spec.describe is not None and tc is not None:
        try:
            spec.describe(params, tc, masked)
        except Exception:
            pass
    _after_apply(spec, params, masked, main, record_replay)


def _after_apply(spec: ToolSpec, params: dict, masked: bool, main, record_replay: bool) -> None:
    """What the window does after any edit: stop the stretched view, log, remember for replay."""
    if main is None or not hasattr(main, "mdi"):
        return
    try:
        sub = main.mdi.activeSubWindow()
    except Exception:
        sub = None
    if not sub:
        return
    view = sub.widget()
    if getattr(view, "autostretch_enabled", False):
        view.set_autostretch(False)
    if spec.log_line is not None and hasattr(main, "_log"):
        main._log(spec.log_line(params, masked))
    if record_replay:
        mw = main
        while mw is not None and not hasattr(mw, "remember_last_headless_command"):
            mw = mw.parent() if hasattr(mw, "parent") else None
        if mw is not None:
            try:
                mw.remember_last_headless_command(
                    command_id=spec.id, preset=params, description=spec.name)
            except Exception as e:
                print(f"Failed to remember {spec.name} last headless command: {e}")


def run_core_on_document(spec: ToolSpec, doc, preset: dict, tc: ToolContext, main=None) -> None:
    """Run a migrated tool on `doc`: source -> core -> mask -> one undo step."""
    imgf = source_float(doc.image)
    if imgf is None:
        return
    tc.is_mono = imgf.ndim == 2 or (imgf.ndim == 3 and imgf.shape[2] == 1)
    mask = active_mask_array(doc) if spec.honors_mask else None
    out = spec.core(imgf, dict(preset or {}), tc)
    if out is None:
        return
    apply_result(doc, out, spec=spec, params=_resolved(spec, preset), base=imgf, mask=mask, tc=tc, main=main)


def _resolved(spec: ToolSpec, preset: dict | None) -> dict:
    """The preset recorded with the edit: every key, defaults filled in."""
    fn = getattr(spec.core, "resolve_params", None)
    return fn(preset or {}) if fn else {**spec.defaults(), **(preset or {})}
