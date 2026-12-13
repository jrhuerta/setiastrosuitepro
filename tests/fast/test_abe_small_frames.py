"""ABE on frames whose fit grid is narrower than two sample patches (S1.3).

At 96x128 and downsample 4 the grid is 24x32 for a 15 px patch, the samples merge to 7 points for a
6-term polynomial, and the background overshoots (output max 0.63 against about 0.27). The fix clamps the
downsample so the grid keeps two patches. Each case is compared with downsample 2 on the same frame.

Fixed in S1.3 (merged in #165). Before it, the cases (96x128 at ds 4/6/8, 192x256 at ds 8) overshot.
"""
from __future__ import annotations

import numpy as np
import pytest

CASES = [(h, w, ds) for h, w in ((96, 128), (192, 256)) for ds in (3, 4, 6, 8)]


def _frame(h, w):
    rng = np.random.default_rng(0)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = (0.1 + 0.2 * xx / w + 0.05 * yy / h + rng.normal(0, 0.01, (h, w))).astype(np.float32)
    return np.stack([img] * 3, -1)


def _abe_max(img, ds):
    from setiastro.saspro.ops.tool_context import ToolContext
    from setiastro.saspro.tool_cores import abe

    return float(abe.core(img, {"downsample": ds}, ToolContext(is_mono=False)).max())


@pytest.mark.parametrize(
    "h,w,ds",
    [pytest.param(h, w, ds, id=f"{h}x{w}-ds{ds}") for h, w, ds in CASES],
)
def test_abe_matches_fine_grid(h, w, ds):
    img = _frame(h, w)
    assert abs(_abe_max(img, ds) - _abe_max(img, 2)) < 0.05
