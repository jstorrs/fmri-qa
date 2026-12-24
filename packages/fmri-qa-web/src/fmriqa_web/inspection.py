"""What the page draws of an analyzed series: its images, curves and readings.

The report and the record are for saving. An inspection is for looking at, so it
adds the pixels and where each reading was measured, and is never saved.

The images are turned from the analysis's (x, y) order to rows and columns with
+y at the top, as a viewer shows them, and every shape with them.
"""

import numpy as np
from mrqa_scan_kit.page.inspection import encode_images

from fmriqa.analysis import Curves, Measurements, QAAnalysis, RoiBox, SummaryImages
from fmriqa.types import BoolArray, FloatArray
from fmriqa_report.content import METRIC_DOCS
from fmriqa_report.summary import acquisition_notes, acquisition_remark

__all__ = ["inspection"]

#: The brightest a ghost can be in the display that shows it, as a share of the signal.
_GHOST_DISPLAY = 0.1


def _turned[Array: (FloatArray, BoolArray)](image: Array) -> Array:
    return image.T[::-1]


def _numbers(values: FloatArray) -> list[float | None]:
    """Return `values` as JSON can hold them: None where not finite."""
    return [float(v) if np.isfinite(v) else None for v in values]


def _map(image: FloatArray, low: float, high: float) -> dict[str, object]:
    """Encode an image for display, `low` as black and `high` as white."""
    span = high - low if high > low else 1.0
    shown = np.clip((np.nan_to_num(_turned(image), nan=low) - low) / span, 0, 1)
    return {"low": low, "high": high, "pixels": encode_images(shown[None])}


def _spread(image: FloatArray) -> dict[str, object]:
    """Encode an image over the range its report panel shows."""
    finite = image[np.isfinite(image)]
    low, high = np.percentile(finite, [2, 98]) if finite.size else (0.0, 1.0)
    return _map(image, float(low), float(high))


def _maps(images: SummaryImages) -> dict[str, object]:
    phantom = images.signal[images.phantom_mask]
    signal = float(phantom.mean()) if phantom.size else float(images.signal.max())
    return {
        "signal": _spread(images.signal),
        "sfnr": _spread(images.sfnr),
        "fluctuation": _spread(np.log10(np.clip(images.fluctuation_noise, 1e-9, None))),
        "static": _spread(images.static_noise),
        "ghost": _map(images.signal, 0.0, _GHOST_DISPLAY * signal),
    }


def _box(roi: RoiBox, height: int) -> dict[str, int]:
    """Return the ROI's first and last row and column in the turned image."""
    return {
        "row0": height - roi.col1,
        "row1": height - 1 - roi.col0,
        "col0": roi.row0,
        "col1": roi.row1 - 1,
    }


def _runs(mask: BoolArray) -> list[list[int]]:
    """Return each unbroken run of a mask's rows as [row, column, length]."""
    turned = _turned(mask)
    edges = np.diff(turned.astype(np.int8), axis=1, prepend=0, append=0)
    starts, ends = np.argwhere(edges == 1), np.argwhere(edges == -1)
    return [
        [int(row), int(first), int(last - first)]
        for (row, first), (_, last) in zip(starts, ends, strict=True)
    ]


def _regions(images: SummaryImages) -> dict[str, object] | None:
    ghost = images.ghost
    if ghost is None:
        return None
    return {
        "pe_ghost": _runs(ghost.pe_ghost),
        "pe_signal": _runs(ghost.pe_signal),
        "ro_ghost": _runs(ghost.ro_ghost),
        "ro_signal": _runs(ghost.ro_signal),
    }


def _metrics(m: Measurements) -> list[dict[str, object]]:
    found = [
        (doc.name, doc.label, doc.value(m), doc.decimals, doc.unit_for(m), doc)
        for doc in METRIC_DOCS
    ]
    return [
        {
            "name": name,
            "label": label,
            "value": value if np.isfinite(value) else None,
            "decimals": decimals,
            "unit": unit,
            "definition": doc.definition,
        }
        for name, label, value, decimals, unit, doc in found
    ]


def _traces(
    series: FloatArray, scales: tuple[float, float], pe_axis: int | None
) -> list[dict[str, object]]:
    """Split a (T, 2) trace by direction, phase encoding first."""
    axes = (0, 1) if pe_axis is None else (pe_axis, 1 - pe_axis)
    names = ("Axis 1", "Axis 2") if pe_axis is None else ("Phase", "Readout")
    return [
        {"label": name, "values": _numbers(series[:, axis] * scales[axis])}
        for name, axis in zip(names, axes, strict=True)
    ]


def _curves(curves: Curves, analysis: QAAnalysis) -> dict[str, object]:
    measurements, voxel = analysis.measurements, analysis.provenance.voxel_mm
    in_mm = measurements.displacement_unit == "mm" and voxel is not None
    scales = (voxel[0], voxel[1]) if in_mm and voxel is not None else (1.0, 1.0)
    weisskoff, psf = curves.weisskoff, curves.psf
    return {
        "time": _numbers(curves.time),
        "signal": _numbers(curves.roi_signal),
        "trend": _numbers(curves.roi_trend),
        "residual": _numbers(curves.roi_residual),
        "outliers_pct": _numbers(100 * curves.outlier_fraction),
        "spectrum_hz": _numbers(curves.spectrum_hz),
        "spectrum": _numbers(curves.spectrum_magnitude),
        "translation": _traces(curves.translation, scales, measurements.pe_axis),
        "center": _traces(curves.com_deviation, scales, measurements.pe_axis),
        "weisskoff": {
            "width": _numbers(weisskoff.roi_sizes),
            "measured_pct": _numbers(100 * weisskoff.cv),
            "ideal_pct": _numbers(100 * weisskoff.cv_ideal),
        },
        "psf": {
            "unit": psf.unit,
            "max": psf.xmax,
            "directions": [
                {
                    "distance": _numbers(psf.displacement[i]),
                    "measured": _numbers(psf.empirical[i]),
                    "model_distance": _numbers(psf.model_x[i]),
                    "model": _numbers(psf.model[i]),
                    "fwhm": psf.fwhm[i] if np.isfinite(psf.fwhm[i]) else None,
                }
                for i in range(2)
            ],
        },
    }


def inspection(analysis: QAAnalysis) -> dict[str, object]:
    """Return what the page draws of an analyzed series, as JSON can hold it.

    Images are uint16 over the range they are shown in, `low` to `high` (the
    logarithm for `fluctuation`). Rows and columns count from 0 and a shape's
    last row and column are part of it.
    """
    images, provenance = analysis.images, analysis.provenance
    height = images.signal.shape[1]
    scanner = " ".join(
        part for part in (provenance.manufacturer, provenance.model) if part
    )
    notes = acquisition_notes(analysis)
    return {
        "kind": "inspection",
        "scanner": scanner or None,
        "serial": provenance.serial,
        "field_strength": provenance.field_strength,
        "datetime": provenance.datetime,
        "series": provenance.series,
        "flip_angle": provenance.flip_angle,
        "tr": provenance.tr,
        "te": provenance.te,
        "voxel_mm": provenance.voxel_mm,
        "matrix": provenance.matrix,
        "volumes": provenance.n_frames,
        "trimmed": provenance.n_trimmed,
        "slice_index": provenance.slice_index,
        "slices": provenance.n_slices,
        "simulated": provenance.simulated,
        "notes": notes or None,
        "remark": acquisition_remark(analysis) or None,
        "metrics": _metrics(analysis.measurements),
        "maps": _maps(images),
        "roi": _box(images.roi, height),
        "outline": [[float(y), float(height - 1 - x)] for x, y in images.phantom_hull],
        "regions": _regions(images),
        "curves": _curves(analysis.curves, analysis),
    }
