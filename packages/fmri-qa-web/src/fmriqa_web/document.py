"""What the page checks itself against, and the `--json` envelope it writes."""

from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError, version

from mrqa_scan_kit.convert import flags

from fmriqa import AnalysisSettings
from fmriqa.analysis.record import JSON_SCHEMA_VERSION, ScanError, record_document

from .series import SeriesFailure, SeriesReport, scan_name

__all__ = ["batch_document", "contract"]

_DISTRIBUTIONS = ("fmri-qa-core", "fmri-qa-io", "fmri-qa-report", "fmri-qa-web")


def batch_document(
    results: Sequence[SeriesReport | SeriesFailure],
    settings: AnalysisSettings | None = None,
) -> dict[str, object]:
    """Wrap a batch's results in the envelope `fmri-qa --json` writes.

    Every series is `requested`; reports give `scans`, failures `errors`, as
    `ScanError`s. The scan and its source are both `<stem>.nii.gz`: the page
    has no path.

    `settings` (default `AnalysisSettings()`) is only echoed into the
    envelope's `config`. It must be the settings the records were computed
    under; nothing here checks that.
    """
    scans = [r.record for r in results if isinstance(r, SeriesReport)]
    errors = [
        ScanError(scan=scan_name(r.stem), source=scan_name(r.stem), error=r.reason)
        for r in results
        if isinstance(r, SeriesFailure)
    ]
    return record_document(
        settings if settings is not None else AnalysisSettings(),
        [scan_name(r.stem) for r in results],
        scans,
        errors,
    )


def contract() -> dict[str, object]:
    """Return what the page must agree with Python on.

    The dcm2niix flags (the defaults `import_dicom` uses) the WASM converter
    must run with, the `--json` schema version, and the installed version of
    each distribution ("unknown" from a bare source tree).
    """
    return {
        "dcm2niix_flags": flags.flags(),
        "json_schema_version": JSON_SCHEMA_VERSION,
        "versions": {name: _version(name) for name in _DISTRIBUTIONS},
    }


def _version(distribution: str) -> str:
    try:
        return version(distribution)
    except PackageNotFoundError:
        return "unknown"
