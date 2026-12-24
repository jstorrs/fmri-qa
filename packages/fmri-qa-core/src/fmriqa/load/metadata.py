"""Read the BIDS sidecar's acquisition metadata into `ScanMeta`.

dcm2niix writes a `.json` sidecar beside every NIfTI it converts; these helpers
read the acquisition metadata out of it, once `fmriqa_io` has parsed the JSON
into a mapping. The sidecar is optional, since a NIfTI exported straight off
the scanner never had one, so its absence leaves fields empty instead of
failing. Phase-encode axis resolution lives in `pe_axis` and TR
resolution in `repetition_time`. The row/col direction word the report header
shows is derived here (`_pe_direction`) from that resolved axis.
"""

import math
from dataclasses import dataclass

from mrqa_scan_kit import fields
from mrqa_scan_kit.types import Sidecar

from ..exceptions import InvalidScanError
from ..types import in_plane
from .pe_axis import PE_ROWCOL

__all__ = [
    "ScanMeta",
    "scan_meta",
]


@dataclass(frozen=True, slots=True)
class ScanMeta:
    """Human-readable acquisition metadata for the report header.

    Geometry (`voxel_mm`, `matrix`) is always present: it comes from the NIfTI
    header. The repetition time is not held here; it is `QAScan.tr`. The rest
    comes from the BIDS JSON sidecar written alongside the NIfTI (dcm2niix) and
    is `None` when no sidecar is found. `voxel_mm` is (row, col, slice-spacing)
    from the header zooms; `slice_thickness` is the excited slab from the
    sidecar (the zoom is spacing, which includes any gap). `pe_dir` is the
    row/col word for the phase-encode axis this scan resolved, and is `None`
    when it resolved none.

    Raises
    ------
    InvalidScanError
        If a voxel size is not positive and finite.
    """

    voxel_mm: tuple[float, float, float]
    matrix: tuple[int, int]
    te: float | None = None  # s
    flip_angle: float | None = None  # degrees
    slice_thickness: float | None = None  # mm
    pe_dir: str | None = None  # "row" / "col"
    coil: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    serial: str | None = None
    field_strength: float | None = None  # tesla
    software: str | None = None
    datetime: str | None = None  # acquisition date and/or time
    series: str | None = None

    def __post_init__(self) -> None:
        """Refuse a voxel size that is not positive and finite."""
        if not all(math.isfinite(z) and z > 0 for z in self.voxel_mm):
            raise InvalidScanError(
                "voxel size", self.voxel_mm, "expected positive finite sizes"
            )


def _pe_direction(pe_axis: int | None) -> str | None:
    """Name the row/col word for the resolved axis, or None if unresolved.

    Derived from `pe_axis` alone, not from the sidecar's
    `InPlanePhaseEncodingDirectionDICOM`. Reading that word gave a second answer
    to a question `pe_axis` had settled, and the two could disagree:
    `pe_axis_from_sidecar` prefers dcm2niix's BIDS fields, so a sidecar whose
    DICOM tag contradicted them gave an axis from one source and a direction
    from the other, and the report showed a direction that was not the axis the
    ghost masks used.

    Returns None when there is no in-plane axis, so a caller falls back to what
    the run used and not to a label for a different axis (see
    `analysis.build._pe_label`).
    """
    axis = in_plane(pe_axis)
    return None if axis is None else PE_ROWCOL[axis]


def scan_meta(
    sidecar: Sidecar,
    *,
    voxel_mm: tuple[float, float, float],
    matrix: tuple[int, int],
    pe_axis: int | None,
) -> ScanMeta:
    """Assemble `ScanMeta` from the NIfTI geometry and (optional) BIDS sidecar.

    `voxel_mm` (header zooms, already in millimeters) and `matrix` come from the
    NIfTI header, which `fmriqa_io` decodes. The sidecar's optional
    fields are type-checked here at the boundary, so a malformed value is
    diagnosed against its file and doesn't surface as an unreadable analysis file
    months later. A field that fails is recorded as unknown, with a warning.

    Raises
    ------
    InvalidScanError
        If a voxel size is not positive and finite (raised by `ScanMeta`).
    """
    return ScanMeta(
        voxel_mm=voxel_mm,
        matrix=matrix,
        te=fields.number(sidecar, "EchoTime"),
        flip_angle=fields.number(sidecar, "FlipAngle"),
        slice_thickness=fields.number(sidecar, "SliceThickness"),
        pe_dir=_pe_direction(pe_axis),
        coil=fields.text(sidecar, "ReceiveCoilName"),
        manufacturer=fields.text(sidecar, "Manufacturer"),
        model=fields.text(sidecar, "ManufacturersModelName"),
        serial=fields.text(sidecar, "DeviceSerialNumber"),
        field_strength=fields.number(sidecar, "MagneticFieldStrength"),
        software=fields.text(sidecar, "SoftwareVersions"),
        datetime=fields.acquisition_time(sidecar),
        series=fields.text(sidecar, "SeriesDescription"),
    )
