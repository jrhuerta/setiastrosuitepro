"""Layers merge keeps a mono image mono (S1.11).

composite_stack always returns 3 channels (the preview canvas renders RGB), and the
merge paths pushed that array into the document as-is, so merging two mono images
gave an RGB image with three identical channels — plus, for "merge to current view",
metadata that still said mono. collapse_mono_composite, now called by both merge
paths, collapses the composite back to the base's mono format when the channels
carry no colour. The case that found it: 305- and 144-frame mono O3 stacks, Normal
blend, opacity 144/449 (a frame-count weighted mean).

The engine's 3-channel-everywhere rule is deliberate (its author's note: mixed
channel inputs — mono base, colour layer, mask — were the painful case, so it just
triplicates mono and treats everything the same). This fix keeps that contract
exactly: composite_stack still triplicates, and mono is restored only at the
document-commit boundary. The masked and mixed-channel cases below pin that.

The S1.11 rows are xfail (not strict) until the fix merges upstream; on the fix
branch they XPASS. The import lives inside the tests so upstream fails cleanly.
"""
from __future__ import annotations

import numpy as np
import pytest

S1_11 = pytest.mark.xfail(strict=False, reason="S1.11: layers merge pushed the 3-channel composite into mono documents")


def _mono(h, w, seed=0):
    rng = np.random.default_rng(seed)
    return rng.normal(0.5, 0.05, (h, w)).astype(np.float32)


@S1_11
def test_layers_merge_keeps_mono():
    from setiastro.saspro.layers import ImageLayer, composite_stack, collapse_mono_composite

    A = _mono(64, 96, 1)                 # e.g. the 305-frame O3 stack
    B = _mono(64, 96, 2)                 # e.g. the 144-frame O3 stack
    comp = composite_stack(A, [ImageLayer(name="B", pixels=B, mode="Normal", opacity=144 / 449)])

    out = collapse_mono_composite(comp, A)
    assert out.ndim == 2, f"merge of mono images must stay mono, got {out.shape}"
    # the values are the frame-count weighted mean, not just a channel dump
    assert np.allclose(out, (305 * A + 144 * B) / 449, atol=1e-6)

    # (H, W, 1) mono base keeps its own format
    comp1 = composite_stack(A[..., None], [ImageLayer(name="B", pixels=B[..., None],
                                                     mode="Normal", opacity=0.5)])
    out1 = collapse_mono_composite(comp1, A[..., None])
    assert out1.shape == (64, 96, 1)

    # a colour layer over a mono base makes the merge genuinely colour
    rgb = np.stack([A, A * 0.9, A * 1.1], -1)
    comp2 = composite_stack(A, [ImageLayer(name="C", pixels=rgb, mode="Normal", opacity=0.5)])
    assert collapse_mono_composite(comp2, A).shape == (64, 96, 3)

    # a colour base stays colour
    comp3 = composite_stack(rgb, [ImageLayer(name="B", pixels=B, mode="Normal", opacity=0.5)])
    assert collapse_mono_composite(comp3, rgb).shape == (64, 96, 3)

    # "merge selected" bakes mono layers into a 3-channel layer; a later merge of
    # that baked layer over the mono base must still collapse
    baked = composite_stack(A, [ImageLayer(name="B", pixels=B, mode="Normal", opacity=0.3207)])
    comp4 = composite_stack(A, [ImageLayer(name="Merged", pixels=baked, mode="Normal", opacity=1.0)])
    assert collapse_mono_composite(comp4, A).ndim == 2

    # masks are 2-D and broadcast uniformly across channels, so masked mono
    # layers still collapse — even when the mask doc itself is RGB (its luma
    # is taken before blending)
    class _Doc:
        def __init__(self, img):
            self.image = img

    grad = np.clip(np.stack([np.linspace(0, 1, 96)] * 64, 0).astype(np.float32), 0, 1)
    masked = ImageLayer(name="B", pixels=B, mode="Normal", opacity=1.0,
                        mask_doc=_Doc(np.stack([grad] * 3, -1)), mask_use_luma=True)
    out5 = collapse_mono_composite(composite_stack(A, [masked]), A)
    assert out5.ndim == 2
    assert np.allclose(out5, A * (1 - grad) + B * grad, atol=1e-5)

    # the case the layers engine's author called out as the reason the engine
    # triplicates everything: mono base + colour layer + mask. The merge must
    # stay colour, with the mask respected.
    rgb_layer = ImageLayer(name="C", pixels=rgb, mode="Normal", opacity=1.0,
                           mask_doc=_Doc(grad), mask_use_luma=True)
    out6 = collapse_mono_composite(composite_stack(A, [rgb_layer]), A)
    assert out6.shape == (64, 96, 3)
    assert np.allclose(out6, np.stack([A] * 3, -1) * (1 - grad[..., None]) + rgb * grad[..., None], atol=1e-5)

    # passthroughs
    assert collapse_mono_composite(None, A) is None
    assert collapse_mono_composite(A, A).shape == (64, 96)


def test_layers_merge_composite_is_three_channel_by_design():
    """Engine contract unchanged: the preview canvas still gets its RGB array.

    Passes on upstream too, on purpose: composite_stack must stay 3-channel so
    the live-preview path that feeds QPixmaps is untouched. Guards the fix
    against someone 'fixing' composite_stack instead of the merge paths.
    """
    from setiastro.saspro.layers import ImageLayer, composite_stack

    A = _mono(32, 48, 3)
    comp = composite_stack(A, [ImageLayer(name="B", pixels=_mono(32, 48, 4),
                                          mode="Normal", opacity=0.5)])
    assert comp.shape == (32, 48, 3)
