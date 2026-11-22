"""Shared types: array dtypes, Literals, the sidecar and the ROI size.

The type primitives every layer uses: the three numpy array aliases, the
`Literal` sets passed and published as options, and the `Sidecar` mapping type.
Nearly every module annotates against them, and a closed option set defined once
can't drift. `FBIRN_ROI_SIZE` is here because both the layer that resolves an
ROI and the analysis file that records the requested size use it, and the analysis file
may not import the prep layer.

`readout_axis` and `in_plane` are the two functions. Each operates on a closed
set defined here. The three layers that need `readout_axis` (ghost, smoothness,
analysis file) would otherwise each spell `1 - pe_axis` and lose the type, and
`in_plane` is here so `settings` can narrow an axis without importing the load
layer.

The frozen dataclass value objects live with the operation that produces them:
`QAImages` in `prep.images`, `PhantomGeometry`/`ROI` in `prep.geometry`,
`ScanMeta` in `load.metadata`, each metric's `*Result` in its `metrics.*`
module, and the aggregate `QAMetrics`/`QAResult` in `pipeline`.
"""

from collections.abc import Mapping
from typing import Literal, get_args

import numpy as np
from numpy.typing import NDArray

__all__ = [
    "ANONYMIZE_MODES",
    "DETREND_METHODS",
    "FBIRN_ROI_SIZE",
    "NAME_STYLES",
    "PE_AXES",
    "ROI_CENTER_MODES",
    "Anonymize",
    "DetrendMethod",
    "NameStyle",
    "PeAxis",
    "RoiCenter",
    "in_plane",
    "readout_axis",
]

# Array aliases. numpy's generic `NDArray` needs a dtype parameter under strict
# typing. Naming the three element kinds the pipeline uses keeps the annotations
# accurate (signal is float64 end to end, since the loader's nibabel `get_fdata`
# returns float64; masks are bool; index/size arrays are int) and lets dtype flow
# through arithmetic instead of decaying to Any.
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.intp]

# A sidecar value, as `json.load` hands it over. An external tool writes the
# sidecar, so nothing here assumes a field has its usual type.
Sidecar = Mapping[str, object]

# Closed sets of option strings, modeled as Literal so a bad value is a type
# error at the call site (see style/architecture.md). The runtime tuple each CLI
# and validator uses is derived from the Literal, so the set is defined once.
#: Detrending method: ``"poly"`` or ``"spline"``.
DetrendMethod = Literal["poly", "spline"]
#: Every `DetrendMethod`, as a tuple.
DETREND_METHODS: tuple[DetrendMethod, ...] = get_args(DetrendMethod)

# ROI localization mode. "image": middle slice + image-center ROI (Glover).
# "phantom": largest-cross-section slice + detected phantom-center ROI.
#: ROI localization mode: ``"image"`` (image center) or ``"phantom"`` (detected phantom
#: center).
RoiCenter = Literal["image", "phantom"]
#: Every `RoiCenter`, as a tuple.
ROI_CENTER_MODES: tuple[RoiCenter, ...] = get_args(RoiCenter)

# Unit a reported length carries: millimeters when the header gave a voxel size,
# voxels when it did not. Published on `Measurements.fwhm_unit` and
# `PsfCurves.unit`, so it is a closed set a reader can switch on.
LengthUnit = Literal["mm", "vox"]

# Phase-encode direction as displayed: the two DICOM in-plane words, or "?"
# when no axis resolved. "?" is a real answer, not a missing one (see
# `analysis.values.Measurements`).
PeLabel = Literal["row", "col", "?"]

# The phase-encode axis as a resolved, in-plane NIfTI voxel-array index. The
# single-slice pipeline measures the Nyquist ghost by rolling the phantom half
# the FOV along one in-plane axis, so 0 and 1 are the only axes it is defined
# on. That makes this a closed set like the option strings above, modeled the
# same way instead of as a bare `int` that each layer re-checks against `(0, 1)`.
#
# It is narrower than what the loader can read: a BIDS sidecar may name the
# through-plane axis (`k`), so `QAScan.pe_axis` stays a plain `int | None` and
# `in_plane` below is the one place that narrows one to the other.
# `AnalysisSettings` narrows an explicit override with it at construction, and
# `validation.validate_qa_run` resolves the axis a run measures on and hands it
# back, so everything inward of that uses this type.
#: In-plane phase-encode axis as a voxel-array index: ``0`` or ``1``.
PeAxis = Literal[0, 1]
#: Every `PeAxis`, as a tuple.
PE_AXES: tuple[PeAxis, ...] = get_args(PeAxis)


def readout_axis(pe_axis: PeAxis) -> PeAxis:
    """Return the readout axis: the in-plane axis other than phase-encode.

    `1 - pe_axis` is shorter but evaluates to a plain `int`, which has to be
    re-narrowed at each use. This keeps the pair closed and gives the readout
    baseline one definition: the ghost's RO mask pair, `SmoothnessResult.ro_axis`
    and the analysis file's RO point-spread curve are all this same fact.
    """
    return 1 if pe_axis == 0 else 0


def in_plane(axis: object) -> PeAxis | None:
    """Narrow `axis` to an in-plane `PeAxis`, or None if it is not one.

    The single narrowing point between what a header or a caller can say and
    what the single-slice pipeline can measure. A BIDS sidecar may name the
    through-plane axis (`k` -> 2), which this pipeline can't use, since every
    ghost statistic rolls the phantom half the FOV along an in-plane axis.
    Narrowing once here keeps a 2 from traveling inward as a plain `int`.

    Only an integer counts. A bool is refused although Python treats it as an
    `int`, and so is a float, even a whole one, since either would otherwise
    pass an equality test against 0 or 1 and travel inward with the wrong type.
    A numpy integer is accepted and returned as a plain `int`, so the axis
    serializes like any other.

    None means "no in-plane axis to work with", and `validate_qa_run`'s return
    value carries it inward that way. `run_qa` treats the two causes
    differently. An absent axis falls through to the Nyquist-ghost estimate. A
    header that named the through-plane axis is refused by `validate_qa_run`, by
    name. An explicit override is narrowed when its `AnalysisSettings` is built,
    so it can't be through-plane.
    """
    if isinstance(axis, bool) or not isinstance(axis, int | np.integer):
        return None
    match int(axis):
        case 0:
            return 0
        case 1:
            return 1
        case _:
            return None


# How much of the DICOM identity dcm2niix keeps in the BIDS sidecar it writes
# (`convert.dcm2niix`). "pii" strips the patient and keeps the dates, which a QA
# import wants: `convert.naming` builds the file name from the series'
# acquisition date and time, and "all" throws that date away. Named here instead
# of using dcm2niix's own `-ba o/y/n` so the choice reads as what it means.
#: Sidecar anonymization level: ``"pii"`` (strip the patient, keep the dates),
#: ``"all"`` or ``"none"``.
Anonymize = Literal["pii", "all", "none"]
#: Every `Anonymize` level, as a tuple.
ANONYMIZE_MODES: tuple[Anonymize, ...] = get_args(Anonymize)

# Which name an imported series is filed under: the one `convert.naming` builds
# from the sidecar (date, time, zero-padded series, description), or whatever
# dcm2niix's own `-f` template produced. See `convert.naming` for how they
# differ.
#: How an imported series is named: ``"qa"`` (date, time, series, description) or
#: ``"dcm2niix"``.
NameStyle = Literal["qa", "dcm2niix"]
#: Every `NameStyle`, as a tuple.
NAME_STYLES: tuple[NameStyle, ...] = get_args(NameStyle)


#: Default side of the square summary ROI, in voxels (FBIRN uses 21).
FBIRN_ROI_SIZE = 21
