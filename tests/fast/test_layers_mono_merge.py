"""Layers merge keeps a mono image mono (S1.11).

composite_stack always returns 3 channels (the preview canvas renders RGB), and the
merge paths pushed that array into the document as-is, so merging two mono images
gave an RGB image with three identical channels — plus, for "merge to current view",
metadata that still said mono. collapse_mono_composite, now called by both merge
paths, collapses the composite back to the base's mono format when the channels
carry no colour. The case that found it: 305- and 144-frame mono O3 stacks, Normal
blend, opacity 144/449 (a frame-count weighted mean).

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
