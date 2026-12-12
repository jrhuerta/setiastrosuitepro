from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from astropy.io import fits


@dataclass(frozen=True)
class SyntheticStackDataset:
    files: list[str]
    frames: list[np.ndarray]
    satmasks: dict[str, np.ndarray]
    shape: tuple[int, int]


def _base_scene(shape: tuple[int, int]) -> np.ndarray:
    height, width = shape
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)

    plane = 0.2 + (xx * 0.013) + (yy * 0.017)

    # Two deterministic synthetic "stars" with broad enough support to exercise tiles.
    star_a = 0.35 * np.exp(-(((xx - 2.5) ** 2) + ((yy - 3.0) ** 2)) / 3.5)
    star_b = 0.25 * np.exp(-(((xx - (width - 3.0)) ** 2) + ((yy - (height - 2.5)) ** 2)) / 5.0)
    return (plane + star_a + star_b).astype(np.float32)


def make_synthetic_stack_dataset(
    root: Path,
    *,
    dataset_name: str,
    n_frames: int = 4,
    shape: tuple[int, int] = (9, 11),
    masked_outlier: tuple[int, int, int] | None = None,
    baked_zero: bool = False,
) -> SyntheticStackDataset:
    """
    Write a deterministic mono FITS stack to ``root``.

    ``masked_outlier`` is ``(frame_index, y, x)``. The selected pixel is replaced with
    a bright outlier and a matching ``*_satmask.npy`` sidecar is written.

    With ``baked_zero`` the pixel is set to 0.0 instead and no sidecar is written: since
    5662656f (2026-08-02) the stacking suite ignores sidecars and treats 0.0 as "no data".
    """
    root.mkdir(parents=True, exist_ok=True)
    base = _base_scene(shape)

    files: list[str] = []
    frames: list[np.ndarray] = []
    satmasks: dict[str, np.ndarray] = {}

    for idx in range(n_frames):
        frame = (base + (idx * 0.015)).astype(np.float32)

        # Add a small deterministic structure so frames differ without randomness.
        frame[(idx + 1) % shape[0], (idx * 2 + 3) % shape[1]] += 0.04

        file_path = root / f"{dataset_name}_{idx:02d}.fits"

        if masked_outlier and idx == masked_outlier[0]:
            _, y, x = masked_outlier
            frame[y, x] = np.float32(0.0 if baked_zero else 5.0)
            satmask = np.zeros(shape, dtype=bool)
            satmask[y, x] = True
            if not baked_zero:
                np.save(file_path.with_suffix("").as_posix() + "_satmask.npy", satmask.astype(np.uint8),
                        allow_pickle=False)
            satmasks[str(file_path)] = satmask

        fits.PrimaryHDU(data=frame).writeto(file_path, overwrite=True)
        files.append(str(file_path))
        frames.append(frame)

    return SyntheticStackDataset(
        files=files,
        frames=frames,
        satmasks=satmasks,
        shape=shape,
    )


def expected_simple_average(
    dataset: SyntheticStackDataset,
    *,
    use_satmasks: bool,
) -> np.ndarray:
    stack = np.stack(dataset.frames, axis=0).astype(np.float32)
    valid = np.isfinite(stack) & (stack != 0.0)

    if use_satmasks:
        forced = np.zeros_like(stack, dtype=bool)
        for frame_idx, file_path in enumerate(dataset.files):
            mask = dataset.satmasks.get(file_path)
            if mask is not None:
                forced[frame_idx] = mask
        valid &= ~forced

    masked = np.where(valid, stack, 0.0)
    counts = valid.sum(axis=0)
    fallback = np.nanmedian(np.where(valid, stack, np.nan), axis=0)
    return np.where(counts > 0, masked.sum(axis=0) / np.maximum(counts, 1), fallback).astype(np.float32)
