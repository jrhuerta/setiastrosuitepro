from __future__ import annotations

import os
from pathlib import Path
import sys
import types
from types import SimpleNamespace


import numpy as np
import pytest
from astropy.io import fits

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from setiastro.saspro import stacking_suite

from stacking_synthetic import expected_simple_average, make_synthetic_stack_dataset


class _DefaultSettings:
    """QSettings stand-in: every read returns the caller's default unless a value is given."""

    def __init__(self, values=None):
        self.values = dict(values or {})

    def value(self, key, default=None, type=None):
        v = self.values.get(key, default)
        return type(v) if type is not None and v is not None else v

    def contains(self, key):
        return key in self.values


class _StackerFake(SimpleNamespace):
    """The attributes a test sets, plus every other StackingSuiteDialog method bound to this fake.

    Upstream adds helper methods to the stacking suite often (AFN, geometry audit, drizzle weights).
    Falling back to the real methods keeps these tests about the integration maths instead of
    breaking each time a new helper appears."""

    def __getattr__(self, name):
        attr = getattr(stacking_suite.StackingSuiteDialog, name, None)
        if callable(attr):
            return types.MethodType(attr, self)
        raise AttributeError(name)



def _fake_stacker(*, chunk_height: int = 4, chunk_width: int = 5) -> SimpleNamespace:
    return _StackerFake(
        settings=_DefaultSettings({"stacking/reject_dilate_px": 0, "stacking/reject_dilate_shape": "square"}),
        rejection_algorithm="Simple Average (No Rejection)",
        chunk_height=chunk_height,
        chunk_width=chunk_width,
        internal_dtype=np.float32,
        sigma_low=3.0,
        sigma_high=3.0,
        kappa=2.5,
        iterations=3,
        trim_fraction=0.1,
        esd_threshold=3.5,
        biweight_constant=6.0,
        modz_threshold=3.5,
        _rej_maps={},
        _orig2norm={},
        orig_by_aligned={},
        _hw_accel_enabled=lambda: False,
        _dtype=lambda: np.float32,
        _afn_models_for_group=lambda *_a, **_k: None,   # AFN off: integrate as before (added upstream after 2026-11)
    )


@pytest.mark.parametrize(
    ("filter_name", "expected"),
    [
        ("SiO3", "DUAL_SII_OIII"),
        pytest.param("SiO3 Dual Narrowband", "DUAL_SII_OIII",
                     marks=pytest.mark.xfail(strict=False, reason="S1.4 / F-003: generic 'dual' marker adds Ha")),
        pytest.param("SII/OIII Dual Band", "DUAL_SII_OIII",
                     marks=pytest.mark.xfail(strict=False, reason="S1.4 / F-003: generic 'dual' marker adds Ha")),
    ],
)
def test_classify_sio3_as_sii_oiii_dualband(filter_name: str, expected: str):
    # The classifier does not need a constructed Qt dialog for this path.
    dialog = stacking_suite.StackingSuiteDialog.__new__(stacking_suite.StackingSuiteDialog)
    assert dialog._classify_filter(filter_name) == expected


def test_build_rejection_layers_from_tile_masks():
    tile_mask_a = np.array([[True, False], [False, True]], dtype=bool)
    tile_mask_b = np.array([[False, True], [False, False]], dtype=bool)
    rejection_map = {
        "frame_0": [(1, 0, tile_mask_a)],
        "frame_1": [(1, 0, tile_mask_b)],
    }

    rej_cnt, rej_frac, rej_any = stacking_suite.build_rejection_layers(
        rejection_map,
        ref_H=3,
        ref_W=4,
        n_frames=4,
        comb_threshold_frac=0.2,
    )

    expected_cnt = np.zeros((3, 4), dtype=np.uint32)
    expected_cnt[0, 1] = 1
    expected_cnt[0, 2] = 1
    expected_cnt[1, 2] = 1

    np.testing.assert_array_equal(rej_cnt, expected_cnt)
    np.testing.assert_allclose(rej_frac, expected_cnt.astype(np.float32) / 4.0)
    np.testing.assert_array_equal(rej_any, expected_cnt > 0)


def test_save_master_with_rejection_layers_writes_expected_hdus(tmp_path: Path):
    out_path = tmp_path / "master_with_rejection.fits"
    image = np.dstack(
        [
            np.full((4, 5), 0.1, dtype=np.float32),
            np.full((4, 5), 0.2, dtype=np.float32),
            np.full((4, 5), 0.3, dtype=np.float32),
        ]
    )
    rej_any = np.zeros((4, 5), dtype=bool)
    rej_any[1, 2] = True
    rej_frac = rej_any.astype(np.float32) * 0.25
    rej_cnt = rej_any.astype(np.uint16)

    stacking_suite._save_master_with_rejection_layers(
        img_array=image,
        hdr=fits.Header(),
        out_path=str(out_path),
        rej_any=rej_any,
        rej_frac=rej_frac,
        rej_cnt=rej_cnt,
    )

    with fits.open(out_path) as hdul:
        assert len(hdul) == 4
        assert hdul[0].data.shape == (3, 4, 5)
        assert hdul[1].header["EXTNAME"] == "REJ_COMB"
        assert hdul[2].header["EXTNAME"] == "REJ_FRAC"
        assert hdul[3].header["EXTNAME"] == "REJ_CNT"
        np.testing.assert_array_equal(hdul[1].data.astype(bool), rej_any)
        np.testing.assert_allclose(hdul[2].data, rej_frac)
        np.testing.assert_array_equal(hdul[3].data, rej_cnt)


def test_normal_integration_matches_numpy_average_on_synthetic_stack(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    dataset = make_synthetic_stack_dataset(tmp_path, dataset_name="simple_avg")
    frame_weights = {path: 1.0 for path in dataset.files}
    stacker = _fake_stacker()

    monkeypatch.setattr(stacking_suite, "_free_torch_memory", lambda: None)

    integrated, per_file_rejections, ref_header = stacking_suite.StackingSuiteDialog.normal_integration_with_rejection(
        stacker,
        "Luminance",
        dataset.files,
        frame_weights,
        collect_per_file_rejections=False,
    )

    expected = expected_simple_average(dataset, use_satmasks=False)

    assert per_file_rejections is None
    assert ref_header is not None
    assert integrated.shape == dataset.shape
    np.testing.assert_allclose(integrated, expected, rtol=0.0, atol=1e-6)

    rej_maps = stacker._rej_maps["Luminance"]
    assert rej_maps["n"] == len(dataset.files)
    assert rej_maps["count"].shape == dataset.shape
    assert not rej_maps["any"].any()
    assert not rej_maps["count"].any()


def test_normal_integration_excludes_baked_zero_pixels_and_reports_rejections(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    dataset = make_synthetic_stack_dataset(
        tmp_path,
        dataset_name="masked_avg",
        masked_outlier=(1, 4, 6),
        baked_zero=True,   # 5662656f retired *_satmask.npy sidecars; removed trails are baked in as 0.0
    )
    frame_weights = {path: 1.0 for path in dataset.files}
    stacker = _fake_stacker()

    monkeypatch.setattr(stacking_suite, "_free_torch_memory", lambda: None)

    integrated, per_file_rejections, _ = stacking_suite.StackingSuiteDialog.normal_integration_with_rejection(
        stacker,
        "MaskedGroup",
        dataset.files,
        frame_weights,
        collect_per_file_rejections=True,
    )

    expected = expected_simple_average(dataset, use_satmasks=False)   # zeros are excluded as no-data
    np.testing.assert_allclose(integrated, expected, rtol=0.0, atol=1e-6)

    assert per_file_rejections is not None
    masked_file = dataset.files[1]
    assert masked_file in per_file_rejections
    assert per_file_rejections[masked_file]

    rej_cnt, rej_frac, rej_any = stacking_suite.build_rejection_layers(
        per_file_rejections,
        ref_H=dataset.shape[0],
        ref_W=dataset.shape[1],
        n_frames=len(dataset.files),
        comb_threshold_frac=0.2,
    )
    # build_rejection_layers counts every recorded code, so the no-data pixel shows here ...
    assert rej_cnt[4, 6] == 1
    assert rej_frac[4, 6] == pytest.approx(0.25)
    assert rej_any[4, 6]

    # ... while the integration's own maps keep it apart: code 2 goes to "nodata", not "count".

    stored = stacker._rej_maps["MaskedGroup"]
    assert stored["count"][4, 6] == 0
    assert stored["nodata"][4, 6] == 1
    assert int(stored["nodata"].sum()) == 1


def test_remove_gradient_stack_abe_enforces_target_shape(monkeypatch: pytest.MonkeyPatch):
    def _stub_remove_poly2_gradient_abe(img, **_kw):
        # Return a deliberately mismatched crop so the wrapper has to restore size.
        return np.asarray(img, dtype=np.float32)[1:-1, 2:-1] + 0.125

    monkeypatch.setattr(stacking_suite, "remove_poly2_gradient_abe", _stub_remove_poly2_gradient_abe)

    stack = np.stack(
        [
            np.arange(35, dtype=np.float32).reshape(5, 7),
            np.arange(35, 70, dtype=np.float32).reshape(5, 7),
        ],
        axis=0,
    )

    out = stacking_suite.remove_gradient_stack_abe(stack, target_hw=(5, 7))

    assert out.shape == stack.shape
    assert out.dtype == np.float32
    assert np.all(np.isfinite(out))
    assert not np.array_equal(out, stack)
    np.testing.assert_allclose(out[:, 1:4, 1:5], stack[:, 1:4, 2:6] + 0.125, rtol=0.0, atol=1e-6)


@pytest.mark.parametrize("square_rotated", [
    pytest.param(False, id="axis-aligned"),
    # 1005077d made the "exact rotated drop" the default square kernel. On an identity transform with
    # a point drop it no longer reproduces the input (98/99 px differ, max 0.10). F-009, report only (R14).
    pytest.param(True, id="exact-rotated", marks=pytest.mark.xfail(strict=True, reason="F-009")),
])
def test_drizzle_stack_one_group_matches_identity_input_for_point_drop(
    square_rotated: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    dataset = make_synthetic_stack_dataset(tmp_path, dataset_name="drizzle_identity", n_frames=2)
    frame_weights = {path: 1.0 for path in dataset.files}
    h, w = dataset.shape
    out_dir = tmp_path / "masters"
    out_dir.mkdir()

    class _Settings:
        def value(self, key, default=None, type=None):
            values = {
                "stacking/drizzle_kernel": "square",
                "stacking/drizzle_square_rotated": square_rotated,
                "stacking/drizzle_gauss_sigma": 0.0,
                "stacking/reject_dilate_px": 0,
                "stacking/reject_dilate_shape": "square",
            }
            value = values.get(key, default)
            if type is not None and value is not None:
                return type(value)
            return value

    def _build_out(directory: str, stem: str, ext: str) -> str:
        return str(Path(directory) / f"{stem}.{ext}")

    xforms = {
        os.path.normpath(path): ("affine", np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32))
        for path in dataset.files
    }

    stacker = _StackerFake(
        stacking_directory=str(tmp_path),
        settings=_Settings(),
        internal_dtype=np.float32,
        _dtype=lambda: np.float32,
        _load_sasd_v2=lambda _path: (h, w, xforms),
        _label_with_dims=lambda label, width, height: f"{label}_{width}x{height}",
        _normalize_master_stem=lambda stem: stem,
        _master_light_dir=lambda: str(out_dir),
        _build_out=_build_out,
        _normalize_stack_01=lambda arr: arr,
        _apply_autocrop=lambda arr, _files, header, scale=1.0, rect_override=None: (arr, header),
        _autocrop_outputs=[],
        _drizzle_gauss_sigma=lambda drop_shrink: max(0.0, 0.5 * float(drop_shrink)),   # the non-manual rule upstream
        _hw_accel_enabled=lambda: False,
    )

    monkeypatch.setattr(stacking_suite, "_free_torch_memory", lambda: None)

    ok = stacking_suite.StackingSuiteDialog.drizzle_stack_one_group(
        stacker,
        group_key="DrizzleIdentity",
        file_list=dataset.files,
        entries=[{"orig": p, "aligned": p, "chan": None} for p in dataset.files],
        transforms_dict={},
        frame_weights=frame_weights,
        scale_factor=1.0,
        drop_shrink=0.0,
        rejection_map={},
        autocrop_enabled=False,
        rect_override=None,
        status_cb=lambda *_: None,
    )

    assert ok is True

    out_path = out_dir / "MasterLight_DrizzleIdentity_11x9_2stacked_drizzle.fit"
    assert out_path.exists()

    with fits.open(out_path) as hdul:
        saved = hdul[0].data.astype(np.float32)
        assert hdul[0].header["DRIZFACTOR"] == pytest.approx(1.0)
        assert hdul[0].header["DROPFRAC"] == pytest.approx(0.0)
        assert hdul[0].header["NCOMBINE"] == 2

    expected = expected_simple_average(dataset, use_satmasks=False)
    np.testing.assert_allclose(saved, expected, rtol=0.0, atol=1e-5)
