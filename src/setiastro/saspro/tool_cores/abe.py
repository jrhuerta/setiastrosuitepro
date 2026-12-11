# src/setiastro/saspro/tool_cores/abe.py
"""
Automatic Background Extraction as a function: float image in, corrected image out.

This is the headless ABE the command line, shortcuts and drops run: automatic
(or given) sample points, no exclusion polygons, optional multiscale gradient
refinement. The fit (`run_abe`), the starless estimate and the gradient stage
(`gradient_refine`) are shared with the ABE dialog's threaded pipeline, which adds
exclusion polygons, the preview cache, the structure document and luma refinement
around them and still commits through its own code (its undo metadata and replay
record differ from the headless ones).

What the core cannot return as pixels comes back in `tc.info`:
  background  the background model (for the optional extra document)
  pc_info     the numbers the run used (for the process console)
`run_on_document` is the thin adapter around the core: replay record, active
mask, the commit through apply_result, and the extra background document.
"""
from __future__ import annotations

import os

import numpy as np

from setiastro.saspro.ops.tool_registry import Param, ToolContext, ToolSpec, register

PARAMS = [
    Param("degree", "int", 2, "Polynomial degree of the background model (0 = RBF surface only).",
          min=0, max=6),
    Param("samples", "int", 120, "Background sample points.", min=20, max=100000),
    Param("downsample", "int", 6, "Fit at 1/N resolution.", min=1, max=64),
    Param("patch", "int", 15, "Sample patch size in pixels.", min=5, max=151),
    Param("rbf", "bool", True, "Add an RBF surface for local structure."),
    Param("rbf_smooth", "float", 1.0, "RBF smoothing.", min=0.0),
    Param("correction_mode", "choice", "subtract", "subtract for additive gradients (light pollution), "
          "divide for multiplicative ones (vignetting).", choices=["subtract", "divide"]),
    Param("make_background_doc", "bool", False, "Also write the background model, as "
          "<output name>_<model name>.<ext>.", flag="--save-background"),
    Param("manual_points", "json", "none", "Sample at these [[x, y], ...] image pixels instead of "
          "choosing points automatically.", flag="--points"),
]


# ---------- multiscale preset parsing ----------
def parse_multiscale_preset(p: dict) -> dict | None:
    """
    Pull the multiscale config out of a preset dict, sanitized, or None when
    the feature is absent/disabled. Declarative (read straight from the
    preset), so it's available BEFORE abe_run runs, which is what lets us
    record it in the Replay params up front.
    """
    _ms = p.get("multiscale", None)
    if not isinstance(_ms, dict) or not bool(_ms.get("enabled", False)):
        return None
    band_lo = int(np.clip(_ms.get("band_lo", 6), 0, 11))
    band_hi = int(np.clip(_ms.get("band_hi", 8), 0, 11))
    if band_hi < band_lo:
        band_lo, band_hi = band_hi, band_lo
    return {
        "enabled": True,
        "darkstar": bool(_ms.get("darkstar", True)),
        "band_lo": band_lo,
        "band_hi": band_hi,
        "include_residual": bool(_ms.get("include_residual", False)),
        "strength": float(np.clip(_ms.get("strength", 1.0), 0.0, 1.0)),
        "protect_k": float(np.clip(_ms.get("protect_k", 3.0), 1.0, 5.0)),
        "smooth_px": float(np.clip(_ms.get("smooth_px", 2.0), 0.0, 10.0)),
        "feather_pct": float(np.clip(_ms.get("feather_pct", 10.0), 0.0, 50.0)),  # 0 => off
        "sigblur_px": float(np.clip(_ms.get("sigblur_px", 8.0), 0.0, 50.0)),
    }


def resolve_params(preset: dict | None) -> dict:
    """The full parameter set a preset means (clamped as the headless run always did)."""
    p = dict(preset or {})
    correction_mode = str(p.get("correction_mode", "subtract")).lower()
    if correction_mode not in ("subtract", "divide"):
        correction_mode = "subtract"
    out = {
        # degree 0 (RBF-only) is allowed, to match the dialog
        "degree": int(np.clip(p.get("degree", 2), 0, 6)),
        "samples": int(np.clip(p.get("samples", 120), 20, 100000)),
        "downsample": int(np.clip(p.get("downsample", 6), 1, 64)),
        "patch": int(np.clip(p.get("patch", 15), 5, 151)),
        "rbf": bool(p.get("rbf", True)),
        "rbf_smooth": float(p.get("rbf_smooth", 1.0)),     # dialog default = 100 x 0.01 = 1.0
        "seed": int(p.get("seed", 42)),
        "make_background_doc": bool(p.get("make_background_doc", False)),
        "correction_mode": correction_mode,
    }
    if "manual_sample_count" in p:
        out["manual_sample_count"] = int(p["manual_sample_count"])
    ms_cfg = parse_multiscale_preset(p)
    if ms_cfg is not None:
        out["multiscale"] = ms_cfg
    return out


def manual_points_for(preset: dict | None, hw: tuple[int, int]):
    """
    Manual sample points (optional), filtered to the image bounds. JSON round-trips
    as [[x,y],...]. abe_run expects FULL-IMAGE pixel coords; None => auto-sample.
    If filtering leaves nothing (e.g. dropped on a much smaller image), fall back
    to auto-sampling.
    """
    _mp = (preset or {}).get("manual_points", None)
    if _mp is None or len(_mp) == 0:
        return None
    mp_arr = np.asarray(_mp, dtype=np.int32)
    if mp_arr.ndim == 2 and mp_arr.shape[1] == 2 and len(mp_arr) > 0:
        H, W = hw
        keep = (
            (mp_arr[:, 0] >= 0) & (mp_arr[:, 0] < W) &
            (mp_arr[:, 1] >= 0) & (mp_arr[:, 1] < H)
        )
        mp_arr = mp_arr[keep]
        return mp_arr if len(mp_arr) > 0 else None
    return None


def replay_params(preset: dict | None, hw: tuple[int, int]) -> dict:
    """What Replay stores: the resolved parameters plus the count of manual points used."""
    p = resolve_params(preset)
    mp = manual_points_for(preset, hw)
    params = {k: p[k] for k in ("degree", "samples", "downsample", "patch", "rbf", "rbf_smooth",
                                "seed", "make_background_doc", "correction_mode")}
    # Replay stores the count only (matches the dialog's _do_apply). The
    # shortcut payload itself carries the full point list via the preset,
    # so shortcut round-trip keeps exact points; "replay last" auto-samples.
    params["manual_sample_count"] = int(len(mp)) if mp is not None else 0
    # Carry multiscale config into the Replay record when enabled (keeps legacy
    # presets byte-identical when off).
    if "multiscale" in p:
        params["multiscale"] = dict(p["multiscale"])
    return params


def run_abe(src01: np.ndarray, *, degree: int, num_samples: int, downsample: int, patch_size: int,
            use_rbf: bool, rbf_smooth: float, correction_mode: str, seed: int,
            exclusion_mask=None, manual_points=None, progress_cb=None, info: dict | None = None):
    """
    The background fit shared by the headless run and the dialog: `abe_run` with a
    seeded generator (a negative seed means an unseeded one). Returns (corrected, background).
    """
    from setiastro.saspro.abe_engine import abe_run
    rng = np.random.default_rng(seed if seed >= 0 else None)
    return abe_run(
        src01,
        degree=degree, num_samples=num_samples, downsample=downsample,
        patch_size=patch_size, use_rbf=use_rbf, rbf_smooth=rbf_smooth,
        exclusion_mask=exclusion_mask,
        return_background=True,
        progress_cb=progress_cb,
        manual_points=manual_points,
        correction_mode=correction_mode,
        rng=rng,
        info=info if info is not None else {},
    )


def starless_for_estimate(corrected: np.ndarray, progress_cb, status_cb):
    """
    The star-removed copy the multiscale stage estimates its gradient on (DarkStar), or None
    when DarkStar returns nothing. Failures raise; each caller words its own message.
    """
    from setiastro.saspro.remove_stars import darkstar_starless_from_array
    est_in = np.clip(np.asarray(corrected, dtype=np.float32), 0.0, 1.0)
    starless, _stars, _mono = darkstar_starless_from_array(
        est_in, use_gpu=True, progress_cb=progress_cb, status_cb=status_cb)
    return starless


def gradient_refine(corrected: np.ndarray, *, estimate_from, mask_from, band_lo: int, band_hi: int,
                    include_residual: bool, strength: float, protect_k: float, protect_grow: int,
                    protect_blur_px: float, smooth_px: float, feather_frac: float,
                    progress_cb=None, info: dict | None = None, **extra):
    """
    The multiscale multiplicative-gradient stage shared by the headless run and the dialog.
    `extra` is passed straight to `multiscale_gradient_correct` (the dialog's protect_blend_mask,
    channels, return_extras, return_debug); the headless run uses none of them.
    """
    from setiastro.saspro.abe_multiscale_gradient import multiscale_gradient_correct
    return multiscale_gradient_correct(
        corrected,
        estimate_from=estimate_from,
        mask_from=mask_from,
        layers=max(band_hi + 1, 9),
        base_sigma=1.0,
        band_lo=band_lo,
        band_hi=band_hi,
        include_residual=include_residual,
        strength=strength,
        protect_k=protect_k,
        protect_grow=protect_grow,
        gradient_smooth_px=smooth_px,
        protect_feather_frac=feather_frac,
        protect_blur_px=protect_blur_px,
        progress_cb=progress_cb,
        info=info,
        **extra,
    )


def core(image: np.ndarray, preset: dict, tc: ToolContext) -> np.ndarray:
    p = resolve_params(preset)
    ms_cfg = p.get("multiscale")
    seed = p["seed"]

    src01 = np.clip(np.asarray(image).astype(np.float32, copy=False), 0.0, 1.0)
    manual_points = manual_points_for(preset, src01.shape[:2])

    # No exclusion polygons in headless mode
    _pc_info: dict = {}   # what the run used, for the process console (abe._describe_abe)
    corrected, bg = run_abe(
        src01,
        degree=p["degree"], num_samples=p["samples"], downsample=p["downsample"],
        patch_size=p["patch"], use_rbf=p["rbf"], rbf_smooth=p["rbf_smooth"],
        correction_mode=p["correction_mode"], seed=seed,
        exclusion_mask=None, manual_points=manual_points, progress_cb=None,
        info=_pc_info,
    )

    # --- Optional multiscale multiplicative-gradient refinement (headless) ---
    # Mirrors ABEDialog._run_abe's Stage 2. Headless has NO exclusion polygon,
    # so there is no protect_blend_mask here: the galaxy-protection composite
    # is a dialog-only feature (a dropped preset flattens the whole frame).
    if ms_cfg is not None and corrected is not None:
        try:
            # protection mask from the star-inclusive image (see dialog path);
            # gradient band still estimated on the starless copy below.
            mask_from = corrected
            estimate_from = corrected
            if ms_cfg["darkstar"]:
                try:
                    starless = starless_for_estimate(
                        corrected, (lambda d, t, s="": True), (lambda m: None))
                    if starless is not None:
                        estimate_from = starless
                except Exception as e:
                    tc.log(f"[ABE/Multiscale] DarkStar unavailable headless ({e}); "
                           f"estimating on corrected image.")

            _est = "starless" if estimate_from is not corrected else "corrected"
            corrected = gradient_refine(
                corrected,
                estimate_from=estimate_from,
                mask_from=mask_from,
                band_lo=ms_cfg["band_lo"],
                band_hi=ms_cfg["band_hi"],
                include_residual=ms_cfg["include_residual"],
                strength=ms_cfg["strength"],
                protect_k=ms_cfg["protect_k"],
                protect_grow=6,
                smooth_px=ms_cfg["smooth_px"],
                feather_frac=ms_cfg["feather_pct"] / 100.0,
                protect_blur_px=ms_cfg["sigblur_px"],
                progress_cb=None,
                info=_pc_info.setdefault("ms", {}),
            )
            _pc_info["ms"].update(
                strength=ms_cfg["strength"], protect_k=ms_cfg["protect_k"], protect_grow=6,
                sig_blur=ms_cfg["sigblur_px"], smooth=ms_cfg["smooth_px"],
                residual=ms_cfg["include_residual"], estimate=_est)
        except Exception as e:
            _pc_info["ms_failed"] = str(e)
            tc.log(f"[ABE/Multiscale] headless refinement failed ({e}); using base ABE result.")

    tc.info["pc_info"] = _pc_info
    tc.info["background"] = bg
    return corrected


core.resolve_params = resolve_params


def step_name(p: dict, masked: bool) -> str:
    p = resolve_params(p)
    return (
        f"ABE (deg={p['degree']}, samples={p['samples']}, ds={p['downsample']}, "
        f"patch={p['patch']}, rbf={'on' if p['rbf'] else 'off'}, s={p['rbf_smooth']:.3f})"
    )


def edit_metadata(p: dict, masked: bool, out, tc=None) -> dict:
    """The metadata ABE always recorded (the plain name, what it ran with, the mask)."""
    r = resolve_params(p)
    mid, mname = (tc.settings.get("mask_meta", (None, None)) if tc is not None else (None, None))
    return {
        "step_name": "ABE",
        "abe": {
            "degree": r["degree"],
            "samples": r["samples"],
            "downsample": r["downsample"],
            "patch": r["patch"],
            "rbf": r["rbf"],
            "rbf_smooth": r["rbf_smooth"],
            "correction_mode": r["correction_mode"],
            "manual_sample_count": int(r.get("manual_sample_count", 0)),
            "exclusion": "none",  # explicit marker for audit/history
            "multiscale": r.get("multiscale"),  # None when disabled
        },
        "masked": bool(mid),
        "mask_id": mid,
        "mask_name": mname,
        "mask_blend": "m*out + (1-m)*src",
    }


def describe(p: dict, tc: ToolContext, masked: bool) -> None:
    """Process-console lines for one Apply (the console lives with the dialog module)."""
    from setiastro.saspro.console_lines import _describe_abe
    r = resolve_params(p)
    _describe_abe(tc.info.get("pc_info", {}), tc.info.get("background"),
                  {"abe": {"degree": r["degree"], "use_rbf": r["rbf"]}}, masked)


# ---------- the adapter around the core ----------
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

def _doc_image_float01(doc) -> np.ndarray | None:
    img = getattr(doc, "image", None)
    if img is None:
        return None
    arr = np.asarray(img)
    if arr.dtype.kind in "ui":
        return (arr.astype(np.float32) / np.iinfo(arr.dtype).max).clip(0.0, 1.0)
    return np.clip(arr.astype(np.float32, copy=False), 0.0, 1.0)


def run_on_document(main_window, doc, preset: dict | None = None) -> None:
    """
    Run ABE on `doc` with `preset`: remember it for Replay, run the core, blend the
    active mask, commit as one undo step, and (when asked) open the background model
    as a new document through main_window.docman.
    """
    from setiastro.saspro.ops.apply_result import apply_result

    p = dict(preset or {})
    src01 = _doc_image_float01(doc)
    if src01 is None:
        return
    params = replay_params(p, src01.shape[:2])

    # Remember this as the last headless command for Replay
    try:
        remember = getattr(main_window, "remember_last_headless_command", None)
        if remember is None:
            remember = getattr(main_window, "_remember_last_headless_command", None)
        if callable(remember):
            remember("abe", params, description="Automatic Background Extraction")
            try:
                if hasattr(main_window, "_log"):
                    main_window._log(
                        f"[Replay] ABE headless stored: command_id='abe', "
                        f"preset_keys={list(params.keys())}"
                    )
            except Exception:
                pass
    except Exception:
        # Do not block ABE if remembering fails
        pass

    def _log(msg):
        try:
            if hasattr(main_window, "_log"):
                main_window._log(msg)
        except Exception:
            pass

    mask, mid, mname = _active_mask_layer(doc)
    tc = ToolContext(log=_log, settings={"mask_meta": (mid, mname)})
    out = core(src01, p, tc)
    if mask is not None:
        mask = _resample_mask(mask, out.shape[:2])
    apply_result(doc, out, spec=SPEC, params=params, base=src01, mask=mask, tc=tc, masked=bool(mid))

    bg = tc.info.get("background")
    if params["make_background_doc"] and bg is not None:
        dm = getattr(main_window, "docman", None)
        if dm is not None:
            base = os.path.splitext(doc.display_name())[0]
            meta_bg = {
                "bit_depth": "32-bit floating point",
                "is_mono": (bg.ndim == 2),
                "source": "ABE background (headless)",
                "from_step": step_name(params, mask is not None),
            }
            doc_bg = dm.open_array(bg.astype(np.float32, copy=False),
                                   metadata=meta_bg,
                                   title=f"{base}_ABE_BG")
            if hasattr(main_window, "_spawn_subwindow_for"):
                main_window._spawn_subwindow_for(doc_bg)


def _run(doc, p, ctx) -> None:
    """Command-line entry: check the points against the image, then run."""
    pts = p.get("manual_points")
    if pts is not None:
        h, w = np.asarray(doc.image).shape[:2]
        from setiastro.saspro.process_cli import _check_points
        _check_points(pts, "ABE --points", hi=(float(w - 1), float(h - 1)))
    # The background model, when asked for, arrives as a new document through
    # main.docman.open_array; the run writes it beside the output.
    run_on_document(ctx.main, doc, p)


SPEC = register(ToolSpec(
    "abe", "Automatic Background Extraction",
    "fit and remove a smooth background gradient.",
    run=_run, params=PARAMS, aliases=["automatic_background_extraction", "background_extraction"],
    notes="The multi-scale gradient option (preset key \"multiscale\") can be given through --preset.",
    core=core, step_name=step_name, describe=describe, edit_metadata=edit_metadata,
))
