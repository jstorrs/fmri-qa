"""The mark that the simulators burn into their images, and how to leave it out."""

import numpy as np
from mrqa_scan_kit.marks import find_marks

from ..types import BoolArray, FloatArray

__all__ = ["simulation_mark"]


def simulation_mark(data: FloatArray) -> BoolArray | None:
    """Return the (X, Y) mask of the mark in an (X, Y, Z, T) series, or None.

    Every slice and volume of a simulated scan has the same mark, so the middle
    slice is enough to find it. None means that there is no mark, as in a scan
    from a scanner.
    """
    middle = data[:, :, data.shape[2] // 2, :]
    marks = find_marks(np.moveaxis(middle, -1, 0))
    return None if marks is None else marks.mask
