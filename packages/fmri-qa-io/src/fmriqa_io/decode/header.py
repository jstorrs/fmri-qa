"""Read the NIfTI header fields the scan needs, in the units the pipeline expects."""

import nibabel as nib
from mrqa_scan_kit.warn import warn

from fmriqa.exceptions import InvalidScanError

__all__ = [
    "TIME_UNIT_SECONDS",
    "header_units",
    "pe_axis_from_header",
]

# NIfTI `xyzt_units` time codes, as nibabel spells them, in seconds. An unknown
# unit is read as seconds, which is what an unlabeled pixdim has always meant in
# practice.
TIME_UNIT_SECONDS: dict[str, float] = {"sec": 1.0, "msec": 1e-3, "usec": 1e-6}

# NIfTI `xyzt_units` spatial codes, as nibabel spells them, in millimeters.
_SPATIAL_UNIT_MM: dict[str, float] = {
    "meter": 1000.0,
    "mm": 1.0,
    "micron": 0.001,
    "unknown": 1.0,
}
# The spatial unit is the low three bits of `xyzt_units`. Codes 4-7 are undefined.
_SPATIAL_UNIT_MASK = 0x07
_LAST_SPATIAL_CODE = 3


def pe_axis_from_header(header: nib.Nifti1Header) -> int | None:
    """Read the PE axis from NIfTI `dim_info`, or None if unset or invalid.

    `dim_info` carries no polarity, which we don't need for ghost placement.
    """
    phase = header.get_dim_info()[1]
    return int(phase) if phase in (0, 1, 2) else None


def header_units(header: nib.Nifti1Header, *, name: str) -> tuple[float, float]:
    """Return millimeters per spatial unit and seconds per time unit.

    pixdim[4] is a bare number. Its unit is in the header's `xyzt_units` field,
    and scanners do write milliseconds there. Read at face value, a 2 s TR
    arrives as 2000, and every duration-derived choice goes quietly wrong: the
    warm-up trim drops no volumes and the detrend fit picks an absurd order,
    while the metrics still look like numbers. Callers scale pixdim and the
    affine by these factors.

    An unknown spatial unit is assumed to be millimeters, with a warning naming
    the scan. If the time code is outside the NIfTI table, the whole field is
    disregarded, even the spatial half: millimeters and seconds are assumed,
    with one warning naming the scan. An unknown time unit (and Hz, ppm and
    rad/s) is read as seconds without a warning.

    Parameters
    ----------
    header : nib.Nifti1Header
        The header to read.
    name : str
        Identifies the scan in a warning.

    Returns
    -------
    tuple[float, float]
        Millimeters per spatial unit, for voxel sizes and the affine, and
        seconds per time unit, for pixdim[4].

    Raises
    ------
    InvalidScanError
        If the spatial unit is not a NIfTI code (0 unknown, 1 m, 2 mm, 3 µm).
    """
    code = int(header["xyzt_units"]) & _SPATIAL_UNIT_MASK
    if code > _LAST_SPATIAL_CODE:
        raise InvalidScanError(
            "NIfTI spatial unit",
            code,
            f"{name}: not a NIfTI spatial unit code (0 unknown, 1 m, 2 mm, 3 µm)",
        )
    try:
        spatial, time = header.get_xyzt_units()
    except KeyError:
        warn(
            f"{name}: NIfTI xyzt_units holds a time code outside the NIfTI "
            "table; assuming millimeters and seconds",
        )
        return 1.0, 1.0
    if spatial == "unknown":
        warn(
            f"{name}: NIfTI spatial unit is unknown; assuming millimeters for "
            "voxel sizes and affine",
        )
    return _SPATIAL_UNIT_MM[spatial], TIME_UNIT_SECONDS.get(time, 1.0)
