"""`AnalysisSettings`: the record of what a run was asked for.

A leaf module below every layer. Both the pipeline that honors the request
(`pipeline.run_qa`) and the analysis file that publishes it
(`analysis.values.QAAnalysis`) use it, and reading an analysis file must not load
the pipeline just to name a type.
"""

import math
from dataclasses import dataclass

from ._records import coerce_float_fields
from .exceptions import InvalidChoiceError, InvalidScanError
from .types import (
    DETREND_METHODS,
    FBIRN_ROI_SIZE,
    ROI_CENTER_MODES,
    DetrendMethod,
    PeAxis,
    RoiCenter,
    in_plane,
)


def require_trim_sec(trim_sec: float) -> None:
    """Require a warm-up trim that names a real duration.

    The one statement of the rule. `AnalysisSettings` applies it to the
    single-slice request, and `validation.validate_hilo_run` to the loose
    `trim_sec` that `run_hilo` takes.

    Raises
    ------
    InvalidScanError
        If `trim_sec` is not finite or is negative.
    """
    if not math.isfinite(trim_sec) or trim_sec < 0:
        raise InvalidScanError(
            "trim_sec",
            trim_sec,
            "expected a finite value greater than or equal to zero",
        )


@dataclass(frozen=True, slots=True)
class AnalysisSettings:
    """The analysis knobs: what a run was asked for and what that resolved to.

    The first five fields are the request. `run_qa`, `preprocess` and `analyze`
    take this record, so re-running with it reproduces the result. `roi_size` is
    the side asked for; the side actually analyzed (the same unless the image is
    smaller) is the ROI the result carries. `detrend_order` is the one resolved
    value: the polynomial degree or spline interior-knot count the detrender
    chose for this series length. A reader needs it but only the pipeline knows
    it. A request that already carries one, such as a published record fed back
    to reproduce its run, is accepted, and the order the new run resolves
    overwrites it.

    `run_qa` writes this record onto its `QAResult`, so an analysis file built from a
    result publishes the settings it was computed with, never a default filled
    in afterwards.

    The constructor raises `InvalidScanError` unless `trim_sec` is a finite
    non-negative duration, `roi_size` is positive, `detrend_order` is absent or
    non-negative, and `pe_axis_override` is absent or an in-plane axis (0 or 1;
    a bool or a float is refused). It raises `InvalidChoiceError` unless
    `detrend` is one of `DETREND_METHODS` and `center` one of
    `ROI_CENTER_MODES`. An integer-valued override such as `numpy.int64(1)` is
    stored as a plain `int`. Holding an `AnalysisSettings` therefore means the
    run can be honored. `run_qa`'s `replace(settings, detrend_order=...)` goes
    through the same check.
    """

    trim_sec: float = 5.0
    detrend: DetrendMethod = "poly"
    center: RoiCenter = "image"
    roi_size: int = FBIRN_ROI_SIZE
    pe_axis_override: PeAxis | None = None
    detrend_order: int | None = None

    def __post_init__(self) -> None:
        """Coerce floats and the axis; refuse any field outside its domain."""
        coerce_float_fields(self)
        require_trim_sec(self.trim_sec)
        if self.roi_size <= 0:
            raise InvalidScanError(
                "roi_size", self.roi_size, "expected a positive integer"
            )
        if self.detrend_order is not None and self.detrend_order < 0:
            raise InvalidScanError(
                "detrend_order",
                self.detrend_order,
                "expected an integer greater than or equal to zero",
            )
        if self.detrend not in DETREND_METHODS:
            raise InvalidChoiceError("detrend", self.detrend, DETREND_METHODS)
        if self.center not in ROI_CENTER_MODES:
            raise InvalidChoiceError("center", self.center, ROI_CENTER_MODES)
        if self.pe_axis_override is not None:
            axis = in_plane(self.pe_axis_override)
            if axis is None:
                raise InvalidScanError(
                    "pe_axis_override", self.pe_axis_override, "expected 0, 1 or None"
                )
            object.__setattr__(self, "pe_axis_override", axis)
