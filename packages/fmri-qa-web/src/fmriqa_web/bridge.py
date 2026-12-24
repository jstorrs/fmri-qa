"""The worker's entry points: the typed API, with strict JSON strings out.

`mrqa_scan_kit.page.bridge` says how buffers come in and why the JSON is strict,
and supplies `names_json`. Records already carry `None` for non-finite floats
(`metric_record`). A report also carries `record_document_json`, the text the
page saves as `<stem>.qa.json` without parsing it.
"""

import math
from collections.abc import Buffer

from mrqa_scan_kit.documents import strict_json
from mrqa_scan_kit.page.bridge import copy_bytes, names_json, series_json
from mrqa_scan_kit.page.series import SeriesFailure

from fmriqa.exceptions import IncompatibleScansError

from .document import batch_document, contract
from .inspection import inspection
from .series import analyze_series, inspect_series, split_noise

__all__ = ["analyze_json", "contract_json", "inspect_json", "names_json", "noise_json"]


def analyze_json(nifti: Buffer, sidecar: Buffer | None, stem: str) -> str:
    """Analyze one series; `{"kind": "report", ...}` or `{"kind": "failure", ...}`.

    A report adds `record_document_json`, the text of its `<stem>.qa.json`:
    the document `fmri-qa --json` prints for that one scan. A series
    that fails to decode, analyze or render is a `"failure"` result, not a
    raise. Raises to JS only `TypeError` for a `nifti` or `sidecar` that is
    not a buffer.
    """
    result = analyze_series(
        copy_bytes(nifti), None if sidecar is None else copy_bytes(sidecar), stem=stem
    )
    return series_json(result, lambda report: batch_document([report]))


def inspect_json(nifti: Buffer, sidecar: Buffer | None, stem: str) -> str:
    """Return what the page draws of one series: `inspection.inspection`.

    The same bytes `analyze_json` had recently are not analyzed again. A series
    that cannot be analyzed gives `{"kind": "failure", "reason": ...}`.
    """
    analysis = inspect_series(
        copy_bytes(nifti), None if sidecar is None else copy_bytes(sidecar), stem=stem
    )
    if isinstance(analysis, SeriesFailure):
        return strict_json({"kind": "failure", "reason": analysis.reason})
    return strict_json(inspection(analysis))


def noise_json(
    high: Buffer, high_sidecar: Buffer, low: Buffer, low_sidecar: Buffer
) -> str:
    """Split the noise of a high and a low flip-angle run of one session.

    `{"kind": "noise", "thermal": ..., "instability": ..., "fell_back": ...}`, the
    two variances as percent of the high-flip signal squared, null where the split
    is undefined. Runs that cannot be paired give `{"kind": "refused", "reason": ...}`.
    """
    try:
        found = split_noise(
            (copy_bytes(high), copy_bytes(high_sidecar)),
            (copy_bytes(low), copy_bytes(low_sidecar)),
        )
    except IncompatibleScansError as exc:
        return strict_json({"kind": "refused", "reason": str(exc)})
    signal = found.mean_high**2

    def share(variance: float) -> float | None:
        value = 1e4 * variance / signal if signal else math.nan
        return value if math.isfinite(value) else None

    return strict_json(
        {
            "kind": "noise",
            "thermal": share(found.thermal_var),
            "instability": share(found.instability_var),
            "fell_back": found.fell_back,
        }
    )


def contract_json() -> str:
    """Return `document.contract()` as JSON. Raises nothing."""
    return strict_json(contract())
