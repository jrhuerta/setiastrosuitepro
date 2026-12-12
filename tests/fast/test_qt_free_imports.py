"""Modules that must stay usable without Qt (S6.2′, S8.2).

Each check runs in a fresh interpreter with every PyQt6 import blocked. Frank made the loader Qt-free
in 3cd130b1 (image_manager_qt split, lazy astropy.wcs); this keeps it that way, and the list grows as
S3/S4 add Qt-free modules. A module that still needs Qt sits in KNOWN_QT with the plan item that frees it.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap

import numpy as np
import pytest

BLOCK = textwrap.dedent("""
    import sys
    class _Block:
        def find_spec(self, name, path, target=None):
            if name == "PyQt6" or name.startswith("PyQt6."):
                raise ImportError("PyQt6 is blocked in this test: " + name)
    sys.meta_path.insert(0, _Block())
""")

QT_FREE = [
    "setiastro.saspro.legacy.image_manager",
    "setiastro.saspro.ops.tool_registry",
    "setiastro.saspro.ops.apply_result",
    "setiastro.saspro.ops.tool_context",
    "setiastro.saspro.nb_filter_names",
    "setiastro.saspro.curves_math",
    "setiastro.saspro.pedestal_math",
    "setiastro.saspro.histogram_transform_math",
    "setiastro.saspro.star_stretch_math",
    "setiastro.saspro.imageops.stretch",
]

# Still Qt-bound at import, with the item that frees them. When one imports cleanly, this test says so.
KNOWN_QT = {
    "setiastro.saspro.imageops.serloader": "S1.7 (unused `from PyQt6 import sip`)",
    "setiastro.saspro.ser_stacker": "S1.7 (through imageops.serloader)",
}


def _run(code: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", BLOCK + code], capture_output=True, text=True,
                          env={**os.environ}, timeout=120)


@pytest.mark.parametrize("module", QT_FREE)
def test_imports_without_qt(module):
    r = _run(f"import {module}")
    assert r.returncode == 0, f"{module} needs Qt at import:\n{r.stderr[-1500:]}"


@pytest.mark.parametrize("module", sorted(KNOWN_QT))
def test_known_qt_bound_modules_still_need_qt(module):
    r = _run(f"import {module}")
    assert r.returncode != 0, f"{module} now imports without Qt: move it to QT_FREE ({KNOWN_QT[module]} done?)"


def test_load_and_save_fits_without_qt(tmp_path):
    from astropy.io import fits
    src = tmp_path / "in.fits"
    out = tmp_path / "out.fits"
    data = (np.arange(3 * 16 * 24, dtype=np.float32).reshape(3, 16, 24) / (3 * 16 * 24))
    fits.PrimaryHDU(data).writeto(src)
    r = _run(textwrap.dedent(f"""
        import numpy as np
        from setiastro.saspro.legacy.image_manager import load_image, save_image
        img, hdr, bit_depth, is_mono = load_image({str(src)!r})[:4]
        assert img.dtype == np.float32 and img.shape == (16, 24, 3), (img.dtype, img.shape)
        save_image(img, {str(out)!r}, "fits", "32-bit floating point", hdr, is_mono)
        print("ok")
    """))
    assert r.returncode == 0 and "ok" in r.stdout, r.stderr[-1500:]
    assert np.allclose(np.moveaxis(fits.getdata(out), 0, -1), np.moveaxis(data, 0, -1), atol=1e-6)
