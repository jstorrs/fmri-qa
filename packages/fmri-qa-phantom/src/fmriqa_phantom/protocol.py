"""The FBIRN stability-scan protocols, as published.

Both scan the phantom straight axial with a single-shot gradient-echo EPI: 22 cm
field of view, 64 x 64 matrix, 4 mm slices with a 1 mm gap, TR 2 s.

- ``first-birn``: the original protocol [1]_. 27 slices, one run of 200 volumes
  at a 90 degree flip. TE is 30 ms at 3 T and above, and 40 ms at 1.5 T.
- ``fbirn``: the protocol adopted from 2007 [2]_. 30 slices, and a pair of runs
  at 77 and 10 degrees that separates thermal from instability noise [3]_.
  Greve et al. shortened the runs to 100 and 50 volumes. Here both have the
  FBIRN QA length of 200, because `fmri-qa-hilo` needs runs of equal length.

References
----------
.. [1] L. Friedman, G. H. Glover, "Report on a multicenter fMRI quality
   assurance protocol," J. Magn. Reson. Imaging 23:827-839, 2006, Table 2.
   doi:10.1002/jmri.20583
.. [2] FBIRN recommendations for multi-center fMRI studies, Supplement IV:
   FBIRN Quality Assurance Program.
.. [3] D. N. Greve et al., "A novel method for quantifying scanner instability
   in fMRI," Magn. Reson. Med. 65:1053-1061, 2011, Table 2.
   doi:10.1002/mrm.22691
"""

import math
from dataclasses import dataclass

from mrqa_scan_kit.exceptions import MrQaError

__all__ = ["PROTOCOLS", "InvalidSettingError", "Protocol", "Run"]


class InvalidSettingError(MrQaError, ValueError):
    """A simulation setting is out of range. Also a `ValueError`."""

    def __init__(self, name: str, value: object, expected: str) -> None:
        super().__init__(f"{name} must be {expected}, got {value!r}")
        self.name = name
        self.value = value


def check_range(
    name: str, value: float, low: float, high: float, *, open_low: bool = False
) -> None:
    """Raise unless `value` is within ``[low, high]``, or ``(low, high]``."""
    # Written so that NaN fails too.
    if not (low < value <= high or (value == low and not open_low)):
        bound = "above" if open_low else "from"
        joint = "and at most" if open_low else "to"
        raise InvalidSettingError(name, value, f"{bound} {low:g} {joint} {high:g}")


@dataclass(frozen=True, slots=True)
class Run:
    """One time series of a protocol.

    Raises
    ------
    InvalidSettingError
        If the flip angle is not within (0, 90] or `volumes` is below 2.
    """

    flip_deg: float
    volumes: int = 200

    def __post_init__(self) -> None:
        """Reject a flip angle or length that cannot be simulated."""
        check_range("flip_deg", self.flip_deg, 0.0, 90.0, open_low=True)
        check_range("volumes", self.volumes, 2, 10_000)


@dataclass(frozen=True, slots=True)
class Protocol:
    """An axial single-shot EPI protocol: its geometry, timing and runs.

    Parameters
    ----------
    name : str
        Names the files and the series.
    runs : tuple of Run
        The time series, in the order they are acquired. At least one.
    slices : int
        Slices, centered on the phantom.
    te_ms, tr_ms : float
        Echo time (when the center of k-space is read) and repetition time.
    matrix : int
        In-plane samples along each axis. Even, as the N/2 ghost needs.
    fov_mm, thickness_mm, gap_mm : float
        In-plane field of view, slice thickness, and the gap between slices.
    echo_spacing_ms : float
        Time between phase-encode lines. The default is that of Greve et al.

    Raises
    ------
    InvalidSettingError
        If a value is out of range, or the readout does not fit between the
        excitation and the next one.
    """

    name: str
    runs: tuple[Run, ...]
    slices: int
    te_ms: float = 30.0
    tr_ms: float = 2000.0
    matrix: int = 64
    fov_mm: float = 220.0
    thickness_mm: float = 4.0
    gap_mm: float = 1.0
    echo_spacing_ms: float = 0.5

    def __post_init__(self) -> None:
        """Reject a protocol that cannot be simulated."""
        if not self.runs:
            raise InvalidSettingError("runs", self.runs, "at least one run")
        check_range("slices", self.slices, 1, 200)
        check_range("matrix", self.matrix, 16, 256)
        if self.matrix % 2:
            raise InvalidSettingError("matrix", self.matrix, "even")
        check_range("tr_ms", self.tr_ms, 0.0, 60_000.0, open_low=True)
        check_range("fov_mm", self.fov_mm, 0.0, 1000.0, open_low=True)
        check_range("thickness_mm", self.thickness_mm, 0.0, 100.0, open_low=True)
        check_range("gap_mm", self.gap_mm, 0.0, 100.0)
        check_range("echo_spacing_ms", self.echo_spacing_ms, 0.0, 10.0, open_low=True)
        half_readout = self.matrix / 2 * self.echo_spacing_ms
        if not (math.isfinite(self.te_ms) and self.te_ms > half_readout):
            raise InvalidSettingError(
                "te_ms", self.te_ms, f"above half the readout, {half_readout:g} ms"
            )
        if self.te_ms + half_readout >= self.tr_ms:
            raise InvalidSettingError(
                "tr_ms", self.tr_ms, "longer than the echo time and readout"
            )

    @property
    def pixel_mm(self) -> float:
        """In-plane pixel size."""
        return self.fov_mm / self.matrix

    @property
    def spacing_mm(self) -> float:
        """Distance between slice centers."""
        return self.thickness_mm + self.gap_mm

    def slice_centers_mm(self) -> tuple[float, ...]:
        """Return the slice positions along the bore, relative to isocenter."""
        middle = (self.slices - 1) / 2
        return tuple((i - middle) * self.spacing_mm for i in range(self.slices))


#: The published protocols by name, at 3 T.
PROTOCOLS: dict[str, Protocol] = {
    "fbirn": Protocol("fbirn", (Run(77.0), Run(10.0)), slices=30),
    "first-birn": Protocol("first-birn", (Run(90.0),), slices=27),
}

#: The first-birn echo time at 1.5 T. Later scanners all use 30 ms.
FIRST_BIRN_TE_1P5T_MS = 40.0
