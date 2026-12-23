"""The worker's entry points: the typed API, with strict JSON strings out.

`mrqa_scan_kit.page.bridge` says how buffers come in and why the JSON is strict,
and supplies `names_json`. Records already carry `None` for non-finite floats
(`metric_record`). A report also carries `record_document_json`, the text the
page saves as `<stem>.qa.json` without parsing it.
"""

from collections.abc import Buffer

from mrqa_scan_kit.documents import strict_json
from mrqa_scan_kit.page.bridge import copy_bytes, names_json, series_json

from .document import batch_document, contract
from .series import analyze_series

__all__ = ["analyze_json", "contract_json", "names_json"]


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


def contract_json() -> str:
    """Return `document.contract()` as JSON. Raises nothing."""
    return strict_json(contract())
