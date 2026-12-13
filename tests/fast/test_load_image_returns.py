"""load_image(..., return_metadata=True) always returns 5 values (S1.5).

A FITS with no image HDU and every RAW file returned 4, so callers that unpack 5 (Supernova/Asteroid
Hunter, Cosmic Clarity) crashed on RAW. xfail (not strict) until the fix merges upstream.
"""
from __future__ import annotations

import numpy as np
import pytest

S1_5 = pytest.mark.xfail(strict=False, reason="S1.5: 4 values for table-only FITS and RAW")


@S1_5
def test_table_only_fits_returns_five(tmp_path):
    from astropy.io import fits
    from setiastro.saspro.legacy.image_manager import load_image

    p = tmp_path / "tables.fits"
    cols = fits.ColDefs([fits.Column(name="a", format="E", array=np.arange(3, dtype=np.float32))])
    fits.HDUList([fits.PrimaryHDU(), fits.BinTableHDU.from_columns(cols)]).writeto(p)
    out = load_image(str(p), return_metadata=True)
    assert len(out) == 5 and out[0] is None
    assert len(load_image(str(p))) == 4


@S1_5
def test_raw_returns_five(tmp_path, monkeypatch):
    from setiastro.saspro.legacy import image_manager as im

    fake = np.full((4, 6), 0.5, np.float32)
    monkeypatch.setattr(im, "_try_load_raw_with_rawpy", lambda *a, **k: (fake, None, 16, True))
    monkeypatch.setattr(im, "_enrich_header_from_exif", lambda hdr, fn: hdr)
    p = tmp_path / "frame.nef"
    p.write_bytes(b"\0")
    out = im.load_image(str(p), return_metadata=True)
    assert len(out) == 5
    assert out[4]["file_path"] == str(p) and out[4]["mono"] is True
    assert len(im.load_image(str(p))) == 4
