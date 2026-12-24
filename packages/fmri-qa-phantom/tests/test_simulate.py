"""The simulated physics, checked against closed forms on noise-free scans."""

import math
from dataclasses import replace

import numpy as np
import pytest

from fmriqa_phantom import (
    PROTOCOLS,
    InvalidSettingError,
    Phantom,
    Protocol,
    Run,
    Scanner,
    simulate,
)
from fmriqa_phantom.simulate import spiked_volumes

IDEAL = Scanner(
    snr=1e6, instability_pct=0.0, drift_pct=0.0, ghost_pct=0.0, shading_pct=0.0
)
C = 32  # the phantom's center voxel


def short(name: str = "fbirn", volumes: int = 6, slices: int = 1) -> Protocol:
    protocol = PROTOCOLS[name]
    runs = tuple(replace(run, volumes=volumes) for run in protocol.runs)
    return replace(protocol, runs=runs, slices=slices)


def test_the_protocols_are_the_published_ones() -> None:
    fbirn, first = PROTOCOLS["fbirn"], PROTOCOLS["first-birn"]
    assert (fbirn.slices, [r.flip_deg for r in fbirn.runs]) == (30, [77.0, 10.0])
    assert (first.slices, [r.flip_deg for r in first.runs]) == (27, [90.0])
    for p in (fbirn, first):
        assert (p.matrix, p.fov_mm, p.thickness_mm, p.gap_mm) == (64, 220, 4, 1)
        assert (p.tr_ms, p.te_ms, p.runs[0].volumes) == (2000, 30, 200)


def test_series_shape_and_determinism() -> None:
    protocol = short(volumes=3, slices=4)
    first = simulate(protocol, seed=5)
    assert first.shape == (64, 64, 4, 3)
    assert np.array_equal(first, simulate(protocol, seed=5))
    assert not np.array_equal(first, simulate(protocol, seed=6))


@pytest.mark.parametrize("index", [0, 1])
def test_signal_follows_the_gradient_echo_equation(index: int) -> None:
    protocol = short()
    e1 = math.exp(-2000 / 1350)

    def steady(flip: float) -> float:
        a = math.radians(flip)
        return math.sin(a) * (1 - e1) / (1 - e1 * math.cos(a))

    flip = protocol.runs[index].flip_deg
    scale = 2000 / steady(77.0)
    roi = simulate(protocol, index, scanner=IDEAL)[C - 5 : C + 5, C - 5 : C + 5, 0]
    means = roi.mean(axis=(0, 1))
    assert means[-1] == pytest.approx(scale * steady(flip), rel=2e-3)
    # Volume 0 meets full magnetization.
    ratio = math.sin(math.radians(flip)) / steady(flip)
    assert means[0] / means[-1] == pytest.approx(ratio, rel=1e-3)


def test_slices_cut_a_sphere() -> None:
    # Nine slices 20 mm apart; the area above half signal is the sphere's section.
    protocol = replace(short(volumes=2, slices=9), gap_mm=16.0)
    series = simulate(protocol, scanner=IDEAL)[..., -1]
    area = (series > 1000).sum(axis=(0, 1)) * protocol.pixel_mm**2
    for z in (0, 40, -60):
        section = math.pi * (87.5**2 - z**2)
        assert area[4 + z // 20] == pytest.approx(section, rel=0.03)


def test_a_slice_outside_the_sphere_is_empty() -> None:
    protocol = replace(short(volumes=2, slices=3), gap_mm=96.0)
    series = simulate(protocol, scanner=IDEAL)[..., -1]
    assert series[..., 1].max() > 1900
    assert series[..., 0].max() < 1


def test_noise_is_the_same_in_both_runs() -> None:
    scanner = replace(IDEAL, snr=100.0)
    for index in (0, 1):
        series = simulate(short(volumes=60), index, scanner=scanner)
        roi = series[C - 8 : C + 8, C - 8 : C + 8, 0, 4:]
        assert roi.std(axis=-1, ddof=1).mean() == pytest.approx(20.0, rel=0.03)


def test_drift_and_shift_span_the_run() -> None:
    scanner = replace(IDEAL, drift_pct=4.0, shift_mm=2.0)
    series = simulate(short(volumes=21), scanner=scanner)[:, :, 0]
    # From volume 4 on the approach to steady state is over.
    center = series[C - 5 : C + 5, C - 5 : C + 5].mean(axis=(0, 1))
    assert center[-1] / center[4] == pytest.approx(1.02 / 0.988, rel=1e-3)
    y = np.arange(64) * PROTOCOLS["fbirn"].pixel_mm
    com = (series.sum(axis=0) * y[:, None]).sum(axis=0) / series.sum(axis=(0, 1))
    assert com[-1] - com[0] == pytest.approx(2.0, abs=0.1)


def test_ghost_is_half_a_field_of_view_along_y() -> None:
    series = simulate(short(), scanner=replace(IDEAL, ghost_pct=5.0))[:, :, 0, -1]
    signal = series[C, C]
    # The sphere is 51 voxels wide. (32, 0) is outside it and at the ghost's
    # center; (0, 32) is as far out along the readout.
    assert series[C, 0:3].mean() / signal == pytest.approx(0.05, rel=0.1)
    assert series[0:3, C].mean() / signal < 0.01


def test_shading_brightens_the_rim_evenly() -> None:
    flat = simulate(short(), scanner=IDEAL)[:, :, 0, -1]
    shaded = simulate(short(), scanner=replace(IDEAL, shading_pct=20.0))[:, :, 0, -1]
    ratio = shaded[C - 20 : C + 21, C] / flat[C - 20 : C + 21, C]
    assert ratio[20] == pytest.approx(1.0, abs=2e-3)
    assert ratio[0] == pytest.approx(ratio[-1], rel=5e-3)
    assert 1.1 < ratio[0] < 1.2


def test_spikes_hit_the_middle_slice_only() -> None:
    protocol = short(volumes=20, slices=3)
    clean = simulate(protocol)
    spiked = simulate(protocol, scanner=Scanner(spikes=2))
    changed = np.abs(spiked - clean).max(axis=(0, 1)) > 0
    assert changed.sum(axis=1).tolist() == [0, 2, 0]
    volumes = spiked_volumes(20, 2, run_index=0, seed=0)
    assert np.flatnonzero(changed[1]).tolist() == volumes


@pytest.mark.parametrize(
    ("build", "name"),
    [
        (lambda: Run(0.0), "flip_deg"),
        (lambda: Run(77.0, volumes=1), "volumes"),
        (lambda: Scanner(snr=math.nan), "snr"),
        (lambda: Scanner(ghost_pct=-1.0), "ghost_pct"),
        (lambda: Phantom(t1_ms=0.0), "t1_ms"),
        (lambda: Protocol("x", (), slices=1), "runs"),
        (lambda: Protocol("x", (Run(77.0),), slices=1, matrix=63), "matrix"),
        (lambda: Protocol("x", (Run(77.0),), slices=1, te_ms=10.0), "te_ms"),
        (lambda: Protocol("x", (Run(77.0),), slices=1, tr_ms=40.0), "tr_ms"),
        (lambda: simulate(short(), phantom=Phantom(diameter_mm=220)), "diameter_mm"),
        (lambda: simulate(short(), seed=-1), "seed"),
        (lambda: simulate(short(), scanner=Scanner(spikes=7)), "spikes"),
    ],
)
def test_impossible_settings_are_refused(build, name) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(InvalidSettingError, match=name):
        build()
