"""Filter-name classifier: what `nb_filter_names.classify_filter_name` returns for real filter names.

nbextract, continuum_subtract, mosaic_master, quick_stack_worker, stacking_prerun and subwindow
all pick channels from this answer, so a changed class silently changes how those tools split data.

The S1.4 rows are the fixed answers. They stay xfails on upstream until the fix merges;
on a branch with the fix they XPASS (listed by `make`), which is the proof. Remove the marker after the merge.
Pending-fix markers are not strict, so a fix branch stays green.
"""
from __future__ import annotations

import pytest

S1_4 = pytest.mark.xfail(strict=False, reason="S1.4 / F-003: a 'dual' or vendor word adds Ha to SII names")

CASES = [
    ("SII/OIII Dual Band", "DUAL_SII_OIII", S1_4),
    ("SiO3 Dual Narrowband", "DUAL_SII_OIII", S1_4),
    ("SII OIII dual", "DUAL_SII_OIII", S1_4),
    ("S2O3 duo", "DUAL_SII_OIII", S1_4),
    ("SII-Hb dual band", "DUAL_SII_HB", S1_4),
    ("Antlia ALP-T SII/OIII", "DUAL_SII_OIII", S1_4),
    ("Askar ColorMagic SII+OIII", "DUAL_SII_OIII", None),
    ("SiHb", "DUAL_SII_HB", None),
    ("L-eXtreme", "DUAL_HA_OIII", None),
    ("Optolong L-eXtreme", "DUAL_HA_OIII", None),
    ("L-eXtreme Ha", "DUAL_HA_OIII", None),
    ("L-Enhance", "DUAL_HA_OIII", None),
    ("L-Ultimate", "DUAL_HA_OIII", None),
    ("Antlia ALP-T Dual Band", "DUAL_HA_OIII", None),
    ("ALP-T", "DUAL_HA_OIII", None),
    ("Ha/OIII dual", "DUAL_HA_OIII", None),
    ("HaOIII", "DUAL_HA_OIII", None),
    ("Dual Band", "DUAL_HA_OIII", None),
    ("Duo-Band", "DUAL_HA_OIII", None),
    ("duoband", "DUAL_HA_OIII", None),
    ("ZWO Duo-Band", "DUAL_HA_OIII", None),
    ("IDAS NBZ", "DUAL_HA_OIII", None),
    ("NBZ-U", "DUAL_HA_OIII", None),
    ("Bicolor", "DUAL_HA_OIII", None),
    ("Ha", "MONO_HA", None),
    ("H-alpha 7nm", "MONO_HA", None),
    ("Hutech Hα", "MONO_HA", None),
    ("SII", "MONO_SII", None),
    ("S2", "MONO_SII", None),
    ("Si", "MONO_SII", None),
    ("OIII", "MONO_OIII", None),
    ("O3", "MONO_OIII", None),
    ("Hb", "MONO_HB", None),
    ("L", "UNKNOWN", None),
    ("R", "UNKNOWN", None),
    ("Lum", "UNKNOWN", None),
    ("Clear", "UNKNOWN", None),
    ("", "UNKNOWN", None),
]


@pytest.mark.parametrize(
    "name,expected",
    [pytest.param(n, e, marks=m or (), id=n or "<empty>") for n, e, m in CASES],
)
def test_classify_filter_name(name, expected):
    from setiastro.saspro.nb_filter_names import classify_filter_name

    assert classify_filter_name(name) == expected
