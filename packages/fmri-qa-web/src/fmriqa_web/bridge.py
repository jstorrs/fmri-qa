"""The worker's entry points: the typed API, with strict JSON strings out.

Pyodide hands Python no `bytes`: the worker converts a JS `Uint8Array` with
`pyodide.toPy`, which gives a `memoryview`, and a JS object or Map of them
gives a `dict[str, memoryview]`. These functions accept any `Buffer` (so
`bytes` too) and copy it to `bytes` once, here; the typed API stays on `bytes`.

`allow_nan=False` makes a stray NaN a raised `ValueError` here instead of a
document a browser's `JSON.parse` rejects. Records already carry `None` for
non-finite floats (`metric_record`). Strings are returned verbatim, so JS must
pass them on unparsed: a JS round trip turns `2.0` into `2`. For the same
reason a report also carries `record_document_json`, the text the page saves
as `<stem>.qa.json` without parsing it.
"""

import json
from collections.abc import Buffer, Mapping
from dataclasses import asdict

from fmriqa.analysis.record import document_text

from . import naming, series
from .document import batch_document, contract

__all__ = ["analyze_json", "contract_json", "names_json"]


def _dumps(value: object) -> str:
    return json.dumps(value, allow_nan=False)


def _bytes(value: Buffer) -> bytes:
    """Copy `value` to bytes; a non-buffer is a `TypeError`, not zero bytes."""
    if not isinstance(value, Buffer):
        raise TypeError(f"expected bytes or a memoryview, got {type(value).__name__}")
    return bytes(value)


def analyze_json(nifti: Buffer, sidecar: Buffer | None, stem: str) -> str:
    """Analyze one series; `{"kind": "report", ...}` or `{"kind": "failure", ...}`.

    A report adds `record_document_json`, the text of its `<stem>.qa.json`:
    the document `fmri-qa --json` prints for that one scan. A series
    that fails to decode, analyze or render is a `"failure"` result, not a
    raise. Raises to JS only `TypeError` for a `nifti` or `sidecar` that is
    not a buffer.
    """
    result = series.analyze_series(
        _bytes(nifti), None if sidecar is None else _bytes(sidecar), stem=stem
    )
    if isinstance(result, series.SeriesReport):
        return _dumps(
            {
                "kind": "report",
                **asdict(result),
                "record_document_json": document_text(batch_document([result])),
            }
        )
    return _dumps({"kind": "failure", **asdict(result)})


def names_json(files: Mapping[str, Buffer]) -> str:
    """Return `name_outputs` as a JSON object, old filename to new.

    Raises to JS `TypeError` for a value that is not a buffer, `ValueError`
    for a name that is not bare, and `NameCollisionError` (a `ValueError`)
    when two files would share a filed name.
    """
    return _dumps(naming.name_outputs({k: _bytes(v) for k, v in files.items()}))


def contract_json() -> str:
    """Return `document.contract()` as JSON. Raises nothing."""
    return _dumps(contract())
