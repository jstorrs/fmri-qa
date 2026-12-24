r"""Simulate a stability run of the FBIRN phantom.

The phantom is a sphere of agar. Each slice is the sphere's exact k-space,
integrated across the slice thickness, weighted by the coil and the EPI readout.
Every volume then scales it by the approach to steady state, the drift and the
scanner's instability, moves it by the frequency drift, adds thermal noise, and
is reconstructed to a magnitude image, from which the coil's shading may be
corrected.

The signal is that of a spoiled gradient echo,

.. math::

    S = M_0 \sin\alpha \, M_z \, e^{-TE/T_2^*}, \qquad
    M_z^{ss} = \frac{1 - E_1}{1 - E_1 \cos\alpha}, \quad E_1 = e^{-TR/T_1}.

Not modeled: the plastic shell, susceptibility distortion and dropout, slice
cross-talk, parallel imaging, and the noise of an array coil's separate
channels. `mrqa_phantom_kit.coil` says how the coils are modeled.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, fields

import numpy as np
import numpy.typing as npt
from mrqa_phantom_kit.coil import (
    HEAD_COILS,
    HeadCoil,
    correction_gain,
    receive_sensitivity,
)
from mrqa_phantom_kit.kspace import (
    Component,
    Disk,
    Grid,
    Sensitivity,
    kspace_noise,
    measure,
    reconstruct,
)
from mrqa_phantom_kit.settings import InvalidSettingError, check_range

from .protocol import Protocol, Run

__all__ = [
    "REFERENCE_SIGNAL",
    "Phantom",
    "Scanner",
    "simulate",
    "spiked_volumes",
    "steady_signal",
]

#: Steady-state signal of a protocol's first run at the phantom's center. The
#: other runs share its receiver gain, so a low flip angle gives a low signal.
REFERENCE_SIGNAL = 2000.0
#: A spike's stripe amplitude, as a fraction of `REFERENCE_SIGNAL`.
SPIKE_AMPLITUDE = 0.05
#: Points of the quadrature across the slice thickness.
_SLICE_POINTS = 8
#: Independent random streams, so that adding a fault leaves the rest unchanged.
_NOISE, _INSTABILITY, _SPIKES = range(3)

_FloatArray = npt.NDArray[np.float64]
_ComplexArray = npt.NDArray[np.complex128]


@dataclass(frozen=True, slots=True)
class Phantom:
    """The FBIRN agar sphere.

    Parameters
    ----------
    diameter_mm : float
        Published as 17.5 cm by Greve et al. and as 17 cm by Friedman and Glover.
    t1_ms : float
        The gel is doped to match gray matter. The default is the gray-matter
        value at 3 T that Greve et al. set the 77 degree flip angle by.
    t2star_ms : float
        FBIRN publishes no value. The default is a plausible one, not a
        measured one. It sets the blur along the phase-encode axis.

    Raises
    ------
    InvalidSettingError
        If a value is not positive, or is implausibly large.
    """

    diameter_mm: float = 175.0
    t1_ms: float = 1350.0
    t2star_ms: float = 60.0

    def __post_init__(self) -> None:
        """Reject a phantom that cannot be simulated."""
        for field in fields(self):
            value = getattr(self, field.name)
            check_range(field.name, value, 0.0, 10_000.0, open_low=True)


@dataclass(frozen=True, slots=True)
class Scanner:
    """How well the scanner performs. The defaults are a healthy 3 T scanner.

    Parameters
    ----------
    snr : float
        Steady-state signal at the phantom's center in the protocol's first run,
        over the thermal noise std. The noise is the same in every run, and
        everywhere in the image unless the coil's shading is corrected.
    instability_pct : float
        Std of the volume-to-volume gain fluctuation, in percent of the signal.
        The default is the average that Greve et al. measured in agar (a signal
        to instability ratio of 1330).
    drift_pct : float
        Linear signal drift from the first volume to the last, in percent.
    ghost_pct : float
        N/2 ghost along the phase-encode axis, in percent of the signal.
    coil : str
        The receive coil, one of `mrqa_phantom_kit.coil.HEAD_COILS`, centered on
        the phantom. An array coil is brightest near its elements, more so with
        more channels. ``uniform`` has no shading.
    coil_correction_pct : float
        How much of the coil's shading the scanner's intensity correction
        removes, in percent. It scales the noise too.
    shift_mm : float
        Movement along the phase-encode axis from the first volume to the last,
        as a drift of the center frequency causes.
    spikes : int
        Volumes hit by an RF spike, one k-space sample of the middle slice each.

    Raises
    ------
    InvalidSettingError
        If a value is out of range.
    """

    snr: float = 450.0
    instability_pct: float = 0.075
    drift_pct: float = 0.3
    ghost_pct: float = 1.0
    coil: HeadCoil = "uniform"
    coil_correction_pct: float = 0.0
    shift_mm: float = 0.0
    spikes: int = 0

    def __post_init__(self) -> None:
        """Reject a value out of range."""
        check_range("snr", self.snr, 1.0, 1e6)
        check_range("instability_pct", self.instability_pct, 0.0, 20.0)
        check_range("drift_pct", self.drift_pct, -50.0, 50.0)
        check_range("ghost_pct", self.ghost_pct, 0.0, 50.0)
        if self.coil not in HEAD_COILS:
            raise InvalidSettingError("coil", self.coil, " or ".join(HEAD_COILS))
        check_range("coil_correction_pct", self.coil_correction_pct, 0.0, 100.0)
        check_range("shift_mm", self.shift_mm, -50.0, 50.0)
        check_range("spikes", self.spikes, 0, 10_000)


def _steady_mz(protocol: Protocol, run: Run, phantom: Phantom) -> float:
    e1 = math.exp(-protocol.tr_ms / phantom.t1_ms)
    return (1 - e1) / (1 - e1 * math.cos(math.radians(run.flip_deg)))


def steady_signal(protocol: Protocol, run: Run, phantom: Phantom) -> float:
    """Return the steady-state signal of `run` at the phantom's center.

    In image units, where the protocol's first run gives `REFERENCE_SIGNAL`.
    """

    def weight(r: Run) -> float:
        return math.sin(math.radians(r.flip_deg)) * _steady_mz(protocol, r, phantom)

    return REFERENCE_SIGNAL * weight(run) / weight(protocol.runs[0])


def _approach(protocol: Protocol, run: Run, phantom: Phantom) -> _FloatArray:
    """Return each volume's signal over the steady state, from full magnetization.

    Mz before each pulse follows ``Mz' = 1 - E1 + E1 cos(a) Mz``, so its distance
    from the steady state shrinks by ``E1 cos(a)`` every TR.
    """
    steady = _steady_mz(protocol, run, phantom)
    decay = math.exp(-protocol.tr_ms / phantom.t1_ms) * math.cos(
        math.radians(run.flip_deg)
    )
    remaining = decay ** np.arange(run.volumes, dtype=np.float64)
    return np.asarray(1 + (1 / steady - 1) * remaining, dtype=np.float64)


def _sphere_slab(
    phantom: Phantom, center_mm: float, thickness_mm: float
) -> list[Component]:
    """Return disks whose sum is the sphere averaged across one slice."""
    radius = phantom.diameter_mm / 2
    low = max(center_mm - thickness_mm / 2, -radius)
    high = min(center_mm + thickness_mm / 2, radius)
    if low >= high:
        return []
    nodes, weights = np.polynomial.legendre.leggauss(_SLICE_POINTS)
    heights = (low + high) / 2 + (high - low) / 2 * nodes
    shares = weights * (high - low) / 2 / thickness_mm
    return [
        Component(Disk((0.0, 0.0), math.sqrt(radius**2 - z**2)), float(share))
        for z, share in zip(heights, shares, strict=True)
    ]


def _coil(
    grid: Grid, scanner: Scanner, slab: list[Component], center_mm: float
) -> tuple[Sensitivity, _FloatArray]:
    """Return the coil's sensitivity across a slice, and the correction's gain."""
    region = max(
        (c.shape for c in slab if isinstance(c.shape, Disk)),
        key=lambda disk: disk.radius_mm,
        default=None,
    )
    if region is None:  # the slice misses the phantom
        return Sensitivity.uniform(grid), np.ones(grid.matrix)
    # The image axes run to the patient's right and anterior, the kit's to the
    # left and posterior.
    sensitivity = receive_sensitivity(
        scanner.coil,
        grid,
        region,
        origin_mm=(0.0, 0.0, center_mm),
        down=(0.0, -1.0, 0.0),
        right=(-1.0, 0.0, 0.0),
    )
    return sensitivity, correction_gain(
        sensitivity, region, scanner.coil_correction_pct
    )


def _readout(protocol: Protocol, phantom: Phantom, ghost_pct: float) -> _ComplexArray:
    """Return the EPI weight of each phase-encode line.

    T2* decay either side of the echo, and a phase error on alternate lines that
    makes an N/2 ghost of ``tan(phase / 2)`` times the signal.
    """
    line = np.arange(protocol.matrix) - protocol.matrix // 2
    decay = np.exp(-line * protocol.echo_spacing_ms / phantom.t2star_ms)
    phase = 2 * math.atan(ghost_pct / 100) * (line % 2)
    return np.asarray(decay * np.exp(1j * phase), dtype=np.complex128)


def _gains(
    protocol: Protocol, run: Run, phantom: Phantom, scanner: Scanner, seed: list[int]
) -> _FloatArray:
    """Return each volume's signal, over the steady state."""
    progress = np.arange(run.volumes) / (run.volumes - 1) - 0.5
    drift = 1 + scanner.drift_pct / 100 * progress
    rng = np.random.default_rng([*seed, _INSTABILITY])
    jitter = 1 + scanner.instability_pct / 100 * rng.normal(size=run.volumes)
    return np.asarray(
        _approach(protocol, run, phantom) * drift * jitter, dtype=np.float64
    )


def _spike_rng(run_index: int, seed: int) -> np.random.Generator:
    return np.random.default_rng([seed, run_index, _SPIKES])


def _choose(volumes: int, count: int, rng: np.random.Generator) -> list[int]:
    if count > volumes:
        raise InvalidSettingError("spikes", count, f"at most the {volumes} volumes")
    return [int(v) for v in rng.choice(volumes, size=count, replace=False)]


def spiked_volumes(volumes: int, count: int, *, run_index: int, seed: int) -> list[int]:
    """Return which volumes of a run `simulate` puts a spike in, from 0, sorted."""
    return sorted(_choose(volumes, count, _spike_rng(run_index, seed)))


def _spikes(
    grid: Grid, volumes: int, count: int, rng: np.random.Generator
) -> dict[int, _ComplexArray]:
    """Return the k-space each spiked volume adds to the middle slice."""
    # `reconstruct` divides by the field of view, so this is the image amplitude.
    amplitude = SPIKE_AMPLITUDE * REFERENCE_SIGNAL * grid.fov_mm[0] * grid.fov_mm[1]
    spikes: dict[int, _ComplexArray] = {}
    for volume in _choose(volumes, count, rng):
        kspace = np.zeros(grid.matrix, dtype=np.complex128)
        phase = np.exp(2j * np.pi * rng.random())
        kspace[tuple(rng.integers(0, grid.matrix[0], size=2))] = amplitude * phase
        spikes[volume] = kspace
    return spikes


def simulate(
    protocol: Protocol,
    run_index: int = 0,
    *,
    phantom: Phantom | None = None,
    scanner: Scanner | None = None,
    seed: int = 0,
    on_volume: Callable[[int], object] | None = None,
) -> npt.NDArray[np.float32]:
    """Simulate one run of a protocol.

    The first volumes are brighter, because the magnetization has not reached
    its steady state. No warm-up volumes are discarded.

    Parameters
    ----------
    protocol : Protocol
        One of `PROTOCOLS`, or a variation of one.
    run_index : int
        Which of ``protocol.runs`` to simulate.
    phantom : Phantom, optional
        Defaults to the FBIRN phantom.
    scanner : Scanner, optional
        Defaults to a healthy scanner.
    seed : int
        Non-negative. The same settings and seed always give the same images.
    on_volume : callable, optional
        Called after each volume with the number done.

    Returns
    -------
    (x, y, z, t) ndarray of float32
        Magnitude images. The phantom's center is voxel ``matrix // 2`` in-plane,
        and phase encoding runs along y.

    Raises
    ------
    InvalidSettingError
        If the phantom does not fit in the field of view, `seed` is negative, or
        there are more spikes than volumes.
    """
    phantom = phantom or Phantom()
    scanner = scanner or Scanner()
    if phantom.diameter_mm >= protocol.fov_mm:
        raise InvalidSettingError(
            "diameter_mm",
            phantom.diameter_mm,
            f"below the {protocol.fov_mm:g} mm field of view",
        )
    if seed < 0:
        raise InvalidSettingError("seed", seed, "zero or more")
    run = protocol.runs[run_index]
    streams = [seed, run_index]

    # The kit's arrays are (y, x), so phase encoding is their first axis.
    n, pixel = protocol.matrix, protocol.pixel_mm
    grid = Grid((n, n), (pixel, pixel))
    ky, _ = grid.k()
    readout = _readout(protocol, phantom, scanner.ghost_pct)[:, None]
    signal = steady_signal(protocol, run, phantom) * readout
    slices: list[_ComplexArray] = []
    corrections: list[_FloatArray] = []
    for z_mm in protocol.slice_centers_mm():
        slab = _sphere_slab(phantom, z_mm, protocol.thickness_mm)
        sensitivity, correction = _coil(grid, scanner, slab, z_mm)
        slices.append(signal * measure(slab, sensitivity))
        corrections.append(correction)
    gains = _gains(protocol, run, phantom, scanner, streams)
    shifts = scanner.shift_mm * np.arange(run.volumes) / (run.volumes - 1)
    moves = np.exp(-2j * np.pi * np.outer(shifts, ky))[:, :, None]
    spikes = _spikes(grid, run.volumes, scanner.spikes, _spike_rng(run_index, seed))
    middle = protocol.slices // 2

    noise = REFERENCE_SIGNAL / scanner.snr
    rng = np.random.default_rng([*streams, _NOISE])
    out = np.empty((n, n, protocol.slices, run.volumes), dtype=np.float32)
    for t in range(run.volumes):
        for z, clean in enumerate(slices):
            kspace = gains[t] * clean * moves[t] + kspace_noise(grid, noise, rng)
            if z == middle and t in spikes:
                kspace = kspace + spikes[t]
            out[:, :, z, t] = (np.abs(reconstruct(kspace, grid)) * corrections[z]).T
        if on_volume:
            on_volume(t + 1)
    return out
