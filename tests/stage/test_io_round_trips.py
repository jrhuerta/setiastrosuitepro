"""I/O round trips (stage tier; S6.1): save with save_image, load with load_image, compare.

Pins what the loader does today for each format and depth: shape, float32 out, values within the
format's precision, and the mono flag. Frank changes I/O (3cd130b1 split it); this catches a change in
what a user gets back from a file. Runs without Qt imported (the loader is Qt-free since 3cd130b1).
"""
from __future__ import annotations

import numpy as np
import pytest

pytestmark = pytest.mark.stage

RNG = np.random.default_rng(7)
RGB = RNG.random((40, 56, 3), dtype=np.float32) * 0.9 + 0.05
MONO = np.ascontiguousarray(RGB[..., 1])

# (extension, format name, bit depth, tolerance in [0, 1] units)
CASES = [
    ("fits", "fits", "32-bit floating point", 1e-7),
    ("fits", "fits", "16-bit", 1.0 / 65535 + 1e-7),
    ("fits", "fits", "8-bit", 1.0 / 255 + 1e-7),
    ("tif", "tiff", "32-bit floating point", 1e-7),
    ("tif", "tiff", "16-bit", 1.0 / 65535 + 1e-7),
    ("png", "png", "8-bit", 1.0 / 255 + 1e-7),
    ("xisf", "xisf", "32-bit floating point", 1e-7),
]


@pytest.mark.parametrize("mono", [False, True], ids=["rgb", "mono"])
@pytest.mark.parametrize("ext,fmt,depth,tol", CASES, ids=[f"{c[1]}-{c[2].split('-')[0]}" for c in CASES])
def test_round_trip(tmp_path, ext, fmt, depth, tol, mono):
    from setiastro.saspro.legacy.image_manager import load_image, save_image
    src = MONO if mono else RGB
    path = tmp_path / f"img.{ext}"
    save_image(src.copy(), str(path), fmt, depth, None, mono)
    assert path.exists(), f"{fmt} {depth}: nothing written"
    img, _hdr, bit_depth, is_mono = load_image(str(path))[:4]
    assert img is not None, f"{fmt} {depth}: load_image returned None"
    assert img.dtype == np.float32
    got = img if img.ndim == src.ndim else (img[..., 0] if img.ndim == 3 and src.ndim == 2 else img)
    assert got.shape == src.shape, (img.shape, src.shape)
    assert bool(is_mono) == mono
    err = float(np.abs(got - src).max())
    assert err <= tol, f"{fmt} {depth} {'mono' if mono else 'rgb'}: max error {err:.3g} > {tol:.3g}"


def test_fits_header_survives(tmp_path):
    from astropy.io import fits
    from setiastro.saspro.legacy.image_manager import load_image, save_image
    hdr = fits.Header()
    hdr["OBJECT"] = "M31"
    hdr["EXPTIME"] = 120.0
    hdr["FILTER"] = "Ha"
    path = tmp_path / "h.fits"
    save_image(RGB.copy(), str(path), "fits", "32-bit floating point", hdr, False)
    _img, h2, _bd, _m = load_image(str(path))[:4]
    assert h2 is not None
    for k, v in (("OBJECT", "M31"), ("EXPTIME", 120.0), ("FILTER", "Ha")):
        assert h2.get(k) == v, (k, h2.get(k))
