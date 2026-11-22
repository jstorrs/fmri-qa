"""Core FBIRN ROI metrics against hand-computed known answers.

Each test builds a `QAImages` directly from a constructed center slice and
fluctuation field (no file I/O, no pipeline) over a full-image ROI. Expected
SNR/SFNR/drift/fluctuation/RDC follow in closed form from the Glover
definitions, so a formula regression changes the number.
"""

import warnings

import numpy as np
import pytest

from fmriqa.metrics.fbirn import (
    drift_percent,
    percent_fluctuation,
    sfnr,
    snr,
    weisskoff,
)
from fmriqa.prep.geometry import ROI
from fmriqa.prep.images import QAImages


def _images(center_slice: np.ndarray, fluctuations: np.ndarray) -> QAImages:
    """A minimal `QAImages` over an (X, Y, T) slice and its residual field."""
    return QAImages(
        center_slice=np.asarray(center_slice, dtype=float),
        fluctuations=np.asarray(fluctuations, dtype=float),
        tr=2.0,
    )


def _full_roi(n: int) -> ROI:
    """An ROI covering the whole n x n image.

    `ROI.index` places the block at `center - (n - 1) // 2`, so centering on
    `(n - 1) // 2` makes it start at 0 and span the full image (0:n, 0:n).
    """
    c = (n - 1) // 2
    return ROI(center=np.array([c, c]), size=n)


def test_snr_matches_the_glover_static_noise_formula() -> None:
    # 4x4 slice, 8 frames. Signal 100 everywhere, plus a static per-voxel odd/even
    # imbalance d = +/-2 (top half +2, bottom half -2). Frame t = 100 + d on even
    # t, 100 - d on odd t, so the temporal mean is 100 and the (sum-odd -
    # sum-even) difference image is -8*d.
    m = np.full((4, 4), 100.0)
    d = np.where(np.arange(4)[:, None] < 2, 2.0, -2.0) * np.ones((4, 4))
    sign = np.where(np.arange(8) % 2 == 0, 1.0, -1.0)  # + on even t, - on odd t
    fluct = d[:, :, None] * sign
    images = _images(m[:, :, None] + fluct, fluct)

    # var(diff)/N = var(-8d)/8 = 64*var(d)/8 = 64*4/8 = 32; SNR = 100/sqrt(32).
    assert np.isclose(snr(images, _full_roi(4)), 100.0 / np.sqrt(32.0))


def _shaded_snr_series(n_frames: int) -> np.ndarray:
    """The SNR test's series over a strongly shaded phantom, `n_frames` long.

    Signal is a steep ramp across the FOV (receive shading) with ROI mean 100,
    plus the same static odd/even imbalance `d = +/-2`. Over an even frame count
    the ramp cancels out of the (odd-sum - even-sum) difference, so SNR is the
    same 100/sqrt(32) as the unshaded case: shading is signal, not noise.
    """
    ramp = np.linspace(50.0, 150.0, 4)[:, None] * np.ones((4, 4))  # ROI mean 100
    d = np.where(np.arange(4)[:, None] < 2, 2.0, -2.0) * np.ones((4, 4))
    sign = np.where(np.arange(n_frames) % 2 == 0, 1.0, -1.0)
    return ramp[:, :, None] + d[:, :, None] * sign


def test_snr_is_unchanged_by_an_odd_trailing_frame() -> None:
    """The static-noise difference is formed over balanced odd/even subsets.

    An odd frame count leaves the sums one frame apart, so the difference carries
    a whole frame of signal and its spatial variation, not the noise, sets the
    denominator. The shaded phantom reads ~35% low that way. Parity depends on
    `--trim-sec`, so without balancing a one-volume change in the warm-up trim
    would change the score.
    """
    even = _shaded_snr_series(8)
    odd = _shaded_snr_series(9)  # one extra frame, same phantom

    expected = 100.0 / np.sqrt(32.0)  # the closed form of the 8-frame case
    assert np.isclose(snr(_images(even, even - 100.0), _full_roi(4)), expected)
    assert np.isclose(snr(_images(odd, odd - 100.0), _full_roi(4)), expected)


def test_snr_is_undefined_without_a_complete_frame_pair() -> None:
    """A single frame has no odd/even pair to difference, so SNR is NaN."""
    one = np.full((4, 4, 1), 100.0)
    assert np.isnan(snr(_images(one, np.zeros_like(one)), _full_roi(4)))


def test_snr_is_undefined_without_static_noise_to_measure_against() -> None:
    """A noiseless series has no static noise, so SNR is undefined, not infinite.

    A constant phantom differences to zero, and dividing by that would report a
    perfect scanner. NaN matches the answer for a series too short to
    difference.
    """
    flat = np.full((4, 4, 8), 100.0)
    assert np.isnan(snr(_images(flat, np.zeros_like(flat)), _full_roi(4)))


def test_sfnr_is_undefined_when_a_roi_voxel_has_no_fluctuation() -> None:
    """One noiseless voxel makes the ROI average of the ratios undefined.

    The voxelwise SFNR is signal over temporal noise, so a voxel with none has no
    ratio, and neither does the average.
    """
    m = np.full((4, 4), 100.0)
    sign = np.where(np.arange(8) % 2 == 0, 1.0, -1.0)
    fluct = 2.0 * np.ones((4, 4))[:, :, None] * sign
    fluct[0, 0] = 0.0  # one voxel is perfectly stable over time
    images = _images(m[:, :, None] + fluct, fluct)

    assert np.isnan(sfnr(images, _full_roi(4)))


def test_sfnr_is_the_roi_mean_of_signal_over_fluctuation_noise() -> None:
    # Signal 100, per-voxel temporal fluctuation of RMS 2 (alternating +/-2), so
    # the voxelwise SFNR image is a uniform 100/2 and its ROI mean is 50.
    m = np.full((4, 4), 100.0)
    sign = np.where(np.arange(8) % 2 == 0, 1.0, -1.0)
    fluct = 2.0 * np.ones((4, 4))[:, :, None] * sign
    images = _images(m[:, :, None] + fluct, fluct)

    assert np.isclose(sfnr(images, _full_roi(4)), 50.0)


def test_sfnr_averages_voxelwise_ratios_rather_than_measuring_the_roi_mean() -> None:
    """With unequal voxel noise the two textbook forms of SFNR disagree.

    Averaging the ROI first lets independent noise cancel, so the ratio of the
    ROI-mean series is not the mean of the voxelwise ratios. The implementation
    uses the latter (Glover 2006), as the report's methods text says. Two voxels
    with orthogonal, zero-mean fluctuations: SDs 1 and 10 over a signal of 100
    give voxelwise ratios 100 and 10, mean 55. The ROI-mean series has SD
    sqrt((1 + 100) / 4), a ratio near 19.9.
    """
    a = np.array([1.0, -1.0, 1.0, -1.0])
    b = 10.0 * np.array([1.0, 1.0, -1.0, -1.0])
    fluct = np.stack([a, b])[:, None, :]  # (2, 1, 4): two voxels, one column
    images = _images(np.full((2, 1, 4), 100.0) + fluct, fluct)
    roi = ROI(center=np.array([0, 0]), size=2)  # rows 0:2 of the one column
    roi_index = (slice(0, 2), slice(0, 1))
    assert roi.index[0] == roi_index[0]  # the ROI is the two voxels built above

    roi_mean_series = fluct[:, 0, :].mean(axis=0)
    of_the_roi_mean = 100.0 / np.std(roi_mean_series, mean=0)

    assert np.isclose(sfnr(images, roi), 55.0)
    assert np.isclose(of_the_roi_mean, 100.0 / np.sqrt(101.0 / 4))
    assert not np.isclose(sfnr(images, roi), of_the_roi_mean)


def test_drift_percent_is_peak_to_peak_of_the_fitted_trend() -> None:
    # trend = center_slice - fluctuations. A centered ramp t-3.5 over 8 frames has
    # peak-to-peak 7 and temporal mean 0, so the mean image stays 100 and the
    # drift is 100 * 7 / 100 = 7 percent.
    ramp = np.arange(8, dtype=float) - 3.5
    center = 100.0 + np.zeros((4, 4))[:, :, None] + ramp
    fluct = np.zeros((4, 4, 8))
    images = _images(center, fluct)

    assert np.isclose(drift_percent(images, _full_roi(4)), 7.0)


def test_percent_fluctuation_is_residual_sd_over_signal() -> None:
    # ROI-mean residual alternates +/-3 (SD about zero = 3) on a 100 signal, so
    # the percent fluctuation is 100 * 3 / 100 = 3.
    m = np.full((4, 4), 100.0)
    sign = np.where(np.arange(8) % 2 == 0, 1.0, -1.0)
    fluct = 3.0 * np.ones((4, 4))[:, :, None] * sign
    images = _images(m[:, :, None] + fluct, fluct)

    assert np.isclose(percent_fluctuation(images, _full_roi(4)), 3.0)


def test_drift_and_fluctuation_are_undefined_on_a_zero_signal_roi() -> None:
    """A zero-signal ROI (background, or suppressed reconstruction) is NaN.

    It is NaN silently. The divide-by-zero is handled on purpose (see the same
    guard on `_roi_cv`/`_roi_cv1` below), and a batch run reprints every warning
    raised while analyzing a scan, so numpy warnings would bury the one that
    matters, a phantom localization failure.
    """
    zeros = np.zeros((3, 3, 8))
    images = _images(zeros, zeros)
    roi = _full_roi(3)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        drift = drift_percent(images, roi)
        fluctuation = percent_fluctuation(images, roi)

    assert np.isnan(drift)
    assert np.isnan(fluctuation)
    assert caught == []


def test_weisskoff_is_undefined_on_a_zero_signal_roi_without_warning() -> None:
    """The same zero-signal guard applies to `_roi_cv`/`_roi_cv1` via `weisskoff`.

    Every entry is NaN, and none of the divisions at any ROI size (`cv`, `cv1`
    and the pooled CV) emits a warning.
    """
    zeros = np.zeros((3, 3, 8))
    images = _images(zeros, zeros)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        wk = weisskoff(images, _full_roi(3))

    assert np.all(np.isnan(wk.cv))
    assert np.all(np.isnan(wk.cv1))
    assert np.isnan(wk.cv1_pooled)
    assert np.isnan(wk.rdc)
    assert caught == []


def test_rdc_is_one_when_every_voxel_shares_the_same_fluctuation() -> None:
    # Perfectly correlated voxels: ROI-averaging removes no variance, so the
    # ROI-mean CV equals the pooled single-voxel CV and RDC = 1 at every size.
    m = np.full((4, 4), 100.0)
    shared = np.where(np.arange(8) % 2 == 0, 1.0, -1.0)  # identical across voxels
    fluct = np.ones((4, 4))[:, :, None] * shared
    images = _images(m[:, :, None] + fluct, fluct)

    wk = weisskoff(images, _full_roi(4))
    assert np.array_equal(wk.roi_sizes, np.arange(1, 5))
    assert np.isclose(wk.rdc, 1.0)
    assert np.allclose(wk.rdc_curve, 1.0)


def test_rdc_exceeds_one_when_voxels_are_independent() -> None:
    # Independent per-voxel noise: averaging over the ROI shrinks the ROI-mean CV
    # while the pooled single-voxel CV stays put, so RDC climbs above 1 and the
    # curve rises with ROI size (the Weisskoff decorrelation the plot measures).
    rng = np.random.default_rng(0)
    m = np.full((16, 16), 100.0)
    fluct = rng.normal(scale=5.0, size=(16, 16, 200))
    fluct -= fluct.mean(axis=-1, keepdims=True)  # zero temporal mean
    images = _images(m[:, :, None] + fluct, fluct)

    wk = weisskoff(images, _full_roi(16))
    assert wk.rdc > 1.0
    assert wk.rdc_curve[-1] > wk.rdc_curve[0]


def test_weisskoff_percent_fluctuation_equals_the_stand_alone_function() -> None:
    """The result's full-ROI value is bit-identical to `percent_fluctuation`."""
    rng = np.random.default_rng(1)
    m = np.full((8, 8), 100.0)
    fluct = rng.normal(scale=5.0, size=(8, 8, 50))
    fluct -= fluct.mean(axis=-1, keepdims=True)
    images = _images(m[:, :, None] + fluct, fluct)
    roi = _full_roi(8)

    assert weisskoff(images, roi).percent_fluctuation == percent_fluctuation(
        images, roi
    )


def test_roi_mean_is_a_float_and_mean_series_is_a_float64_series() -> None:
    rng = np.random.default_rng(2)
    image = rng.normal(size=(6, 6))
    stack = rng.normal(size=(6, 6, 5))
    roi = ROI(center=np.array([3, 3]), size=3)
    block = roi.index

    assert type(roi.mean(image)) is float
    assert roi.mean(image) == image[block].mean(axis=(0, 1))
    series = roi.mean_series(stack)
    assert series.shape == (5,)
    assert series.dtype == np.float64
    np.testing.assert_array_equal(series, stack[block].mean(axis=(0, 1)))


def test_roi_mean_rejects_a_stack_instead_of_returning_a_series() -> None:
    roi = ROI(center=np.array([3, 3]), size=3)

    with pytest.raises(TypeError):
        roi.mean(np.zeros((6, 6, 5)))
