"""Geometry and acquisition checks a high/low scan pair must satisfy before pooling."""

import numpy as np

from ..exceptions import IncompatibleScansError
from ..load.scan import QAScan

_GEOMETRY_RTOL = 1e-5
_GEOMETRY_ATOL = 1e-4


def require_compatible_scans(high: QAScan, low: QAScan) -> None:
    """Require matching geometry and acquisition parameters before pooling.

    The runs may have different numbers of frames: `run_hilo` reads the longer one
    only as far as the shorter one goes.

    Affines and voxel sizes are in millimeters, as supplied by `fmriqa_io.load_scan`
    or by callers constructing `QAScan` directly.
    """
    if high.data.shape[:3] != low.data.shape[:3]:
        raise IncompatibleScansError(
            "data geometry",
            high.data.shape[:3],
            low.data.shape[:3],
            "the scans must differ only in flip angle and length",
        )
    if not np.isclose(high.tr, low.tr, rtol=_GEOMETRY_RTOL, atol=_GEOMETRY_ATOL):
        raise IncompatibleScansError("TR", high.tr, low.tr)

    if (high.affine is None) != (low.affine is None):
        raise IncompatibleScansError("affine", high.affine, low.affine)
    if (
        high.affine is not None
        and low.affine is not None
        and not np.allclose(
            high.affine,
            low.affine,
            rtol=_GEOMETRY_RTOL,
            atol=_GEOMETRY_ATOL,
        )
    ):
        raise IncompatibleScansError("affine", high.affine, low.affine)

    if high.meta is None or low.meta is None:
        return
    if not np.allclose(
        high.meta.voxel_mm,
        low.meta.voxel_mm,
        rtol=_GEOMETRY_RTOL,
        atol=_GEOMETRY_ATOL,
    ):
        raise IncompatibleScansError(
            "voxel size", high.meta.voxel_mm, low.meta.voxel_mm
        )
    if (
        high.meta.te is not None
        and low.meta.te is not None
        and not np.isclose(
            high.meta.te,
            low.meta.te,
            rtol=_GEOMETRY_RTOL,
            atol=_GEOMETRY_ATOL,
        )
    ):
        raise IncompatibleScansError("TE", high.meta.te, low.meta.te)
