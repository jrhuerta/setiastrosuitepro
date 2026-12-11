from __future__ import annotations
import numpy as np
from PyQt6.QtWidgets import QDialog, QFormLayout, QDialogButtonBox, QSpinBox, QDoubleSpinBox, QMessageBox
from .wavescalede import compute_wavescale_dse
from .wavescale_hdr import blend_amount, clamp_amount

# ─────────────────────────────────────────────────────────────────────────────
# Preset editor
# ─────────────────────────────────────────────────────────────────────────────
class WaveScaleDSEPresetDialog(QDialog):
    def __init__(self, parent=None, initial: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("WaveScale Dark Enhancer — Preset"))
        p = dict(initial or {})
        f = QFormLayout(self)

        self.n_scales = QSpinBox()
        self.n_scales.setRange(2, 10)
        self.n_scales.setValue(int(p.get("n_scales", 6)))

        self.boost = QDoubleSpinBox()
        self.boost.setRange(0.10, 10.00)
        self.boost.setDecimals(2)
        self.boost.setSingleStep(0.05)
        self.boost.setValue(float(p.get("boost_factor", 5.0)))

        self.gamma = QDoubleSpinBox()
        self.gamma.setRange(0.10, 10.00)
        self.gamma.setDecimals(2)
        self.gamma.setSingleStep(0.10)
        self.gamma.setValue(float(p.get("mask_gamma", 1.0)))

        self.iters = QSpinBox()
        self.iters.setRange(1, 10)
        self.iters.setValue(int(p.get("iterations", 2)))

        self.amount = QSpinBox()
        self.amount.setRange(0, 100)
        self.amount.setSuffix(" %")
        self.amount.setValue(int(round(clamp_amount(p.get("amount", 1.0)) * 100)))

        f.addRow(self.tr("Number of Scales:"), self.n_scales)
        f.addRow(self.tr("Boost Factor:"), self.boost)
        f.addRow(self.tr("Mask Gamma:"), self.gamma)
        f.addRow(self.tr("Iterations:"), self.iters)
        f.addRow(self.tr("Amount:"), self.amount)

        # Same wording as the WaveScale Dark Enhancer dialog's tooltips.
        tips = (
            (self.n_scales, self.tr(
                "Number of Scales (2-10)\n\n"
                "How many wavelet detail layers the luminance is split into. Each layer holds "
                "detail about twice the size of the one before (1, 2, 4, 8 px...). The finest "
                "layer (about 1 px, mostly noise) is never boosted, so 6 scales work on dark "
                "structure from about 2 to 32 px.\n\n"
                "Higher -> larger dark structures enhanced. Default: 6.")),
            (self.boost, self.tr(
                "Boost Factor (0.10-10.00)\n\n"
                "Strength of the shadow contrast boost: dark detail is pushed darker where "
                "the Dark Mask is white.\n\n"
                "1.0 = no change; below 1.0 softens shadow contrast; 3-5 is the usual range; "
                "above ~7 can look cut out. Default: 5.00.")),
            (self.gamma, self.tr(
                "Mask Gamma (0.10-10.00)\n\n"
                "Shapes the Dark Mask shown in its own window.\n\n"
                "Higher -> only the strongest dark features, such as prominent dust lanes. "
                "Lower -> spreads into subtler shadow texture. Default: 1.00.")),
            (self.iters, self.tr(
                "Iterations (1-10)\n\n"
                "How many times the whole enhancement runs. The mask is rebuilt from the result "
                "each time, so later passes reach detail the first one revealed.\n\n"
                "Higher -> deeper and slower; above 5 rarely helps. Default: 2.")),
            (self.amount, self.tr(
                "Amount (0-100%)\n\n"
                "Blends the finished result with the original image. 100% is the "
                "full effect, 0% leaves the image unchanged.\n\n"
                "Default: 100%.")),
        )
        for w, tip in tips:
            w.setToolTip(tip)
            lab = f.labelForField(w)
            if lab is not None:
                lab.setToolTip(tip)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, parent=self)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)
        f.addRow(btns)

    def result_dict(self) -> dict:
        return {
            "n_scales": int(self.n_scales.value()),
            "boost_factor": float(self.boost.value()),
            "mask_gamma": float(self.gamma.value()),
            "iterations": int(self.iters.value()),
            "amount": float(self.amount.value()) / 100.0,
        }




# ─────────────────────────────────────────────────────────────────────────────
# Headless runner (exactly like UI: compute → blend by active mask → apply)
# ─────────────────────────────────────────────────────────────────────────────
def run_wavescalede_via_preset(main, preset: dict | None = None, target_doc=None,
                               mask_out: list | None = None):
    """
    mask_out: a list to receive the darkness mask the enhancement used (2-D
    float32, the dialog's mask window at full size; with several iterations,
    the last pass's), appended once the edit is applied.
    """
    import numpy as np
    from PyQt6.QtWidgets import QMessageBox

    p = dict(preset or {})

    # --- sanitize to UI limits so replay is clean ---
    from setiastro.saspro.tool_cores.wavescale_dark_enhance import SPEC, resolve_params
    params = resolve_params(p)

    # --- store for Replay (prefer unified helper) ---
    try:
        remember = getattr(main, "remember_last_headless_command", None)
        if remember is None:
            remember = getattr(main, "_remember_last_headless_command", None)
        if callable(remember):
            remember("wavescale_dark_enhance", params, description="WaveScale Dark Enhance")
        else:
            setattr(main, "_last_headless_command", {
                "command_id": "wavescale_dark_enhance",
                "preset": dict(params),
            })
    except Exception:
        pass

    # resolve target doc
    from setiastro.saspro.headless_utils import normalize_headless_main, unwrap_docproxy

    main, doc, _dm = normalize_headless_main(main, target_doc)
    if doc is None or getattr(doc, "image", None) is None:
        from PyQt6.QtCore import QCoreApplication
        QMessageBox.warning(main or None, QCoreApplication.translate("WaveScaleDSEPresetDialog", "WaveScale Dark Enhancer"), QCoreApplication.translate(
            "WaveScaleDSEPresetDialog",
            "Open an image first (File > Open, or drag a file onto SASpro), "
            "then click its window so it is the active image."))
        return

    # compute like the dialog (the core), then commit through the shared apply step
    from setiastro.saspro.ops.apply_result import apply_result
    from setiastro.saspro.ops.tool_registry import ToolContext

    base = np.asarray(doc.image, dtype=np.float32)
    # fetch active doc mask -> 2D [0..1], resized to image (same logic as dialog)
    doc_mask = _get_doc_active_mask_2d(doc, target_hw=base.shape[:2])
    tc = ToolContext(settings={"mask": doc_mask},
                     is_mono=base.ndim == 2 or (base.ndim == 3 and base.shape[2] == 1))
    result = SPEC.core(base, params, tc)

    try:
        tc.info["edit_metadata"] = {
            "wavescale_dark_enhance": dict(params),
            "masked": bool(doc_mask is not None),
            "mask_blend": "m*out + (1-m)*src" if doc_mask is not None else "none",
            "bit_depth": "32-bit floating point",
            "is_mono": (result.ndim == 2 or (result.ndim == 3 and result.shape[2] == 1)),
        }
        # describe=False: the console lines are written below, as before
        apply_result(doc, result, spec=SPEC, params=params, tc=tc, masked=doc_mask is not None,
                     describe=False)
    except Exception as e:
        from PyQt6.QtCore import QCoreApplication
        QMessageBox.critical(main, QCoreApplication.translate("WaveScaleDSEPresetDialog", "WaveScale Dark Enhancer"), QCoreApplication.translate("WaveScaleDSEPresetDialog", "Failed to write to document:\n{0}").format(e))
        return
    # process console: the same lines as the dialog's Apply (shortcut drops, bundles)
    if SPEC.describe is not None:
        try:
            SPEC.describe(params, tc, doc_mask is not None)
        except Exception:
            pass
    if mask_out is not None:
        mask_out.append(tc.info["mask"])


# ─────────────────────────────────────────────────────────────────────────────
# Helpers (mirror dialog’s mask resolution)
# ─────────────────────────────────────────────────────────────────────────────
def _get_doc_active_mask_2d(doc, *, target_hw):
    """
    Return the document's active mask as 2-D float32 [0..1], resized to target_hw.
    """
    mid = getattr(doc, "active_mask_id", None)
    if not mid:
        return None
    masks = getattr(doc, "masks", {}) or {}
    layer = masks.get(mid)
    if layer is None:
        return None

    data = None
    for attr in ("data", "mask", "image", "array"):
        if hasattr(layer, attr):
            val = getattr(layer, attr)
            if val is not None:
                data = val
                break
    if data is None and isinstance(layer, dict):
        for key in ("data", "mask", "image", "array"):
            if key in layer and layer[key] is not None:
                data = layer[key]
                break
    if data is None and isinstance(layer, np.ndarray):
        data = layer
    if data is None:
        return None

    m = np.asarray(data)
    if m.ndim == 3:
        m = m.mean(axis=2)

    m = m.astype(np.float32, copy=False)
    mx = float(m.max()) if m.size else 1.0
    if mx > 1.0:
        # a new array: astype(copy=False) can hand back the document's own
        # float32 mask, which `m /= mx` divided in place (the dialog's fix)
        m = m / mx
    m = np.clip(m, 0.0, 1.0)

    H, W = target_hw
    if m.shape != (H, W):
        yi = (np.linspace(0, m.shape[0] - 1, H)).astype(np.int32)
        xi = (np.linspace(0, m.shape[1] - 1, W)).astype(np.int32)
        m = m[yi][:, xi]
    return m
