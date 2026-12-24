"""Analyze one converted series from bytes, and render its report page.

The page hands over a NIfTI's bytes and its sidecar's and gets back a
`SeriesReport` or a `SeriesFailure`. One series' failure is a value, so a batch
carries on past it, as `fmriqa_launcher.session` does. This mirrors the
launcher's `_publish_series` without its files.
"""

from mrqa_scan_kit.page.inspection import RecentAnalyses, digest
from mrqa_scan_kit.page.series import (
    SeriesFailure,
    SeriesReport,
    run_series,
    scan_name,
)

import fmriqa
from fmriqa import AnalysisSettings
from fmriqa.analysis import QAAnalysis
from fmriqa.analysis.record import metric_record
from fmriqa.hilo import HiLoResult, run_hilo
from fmriqa.load.scan import QAScan
from fmriqa_io.decode import scan_from_bytes
from fmriqa_report.formats.html.run import render_run_page

__all__ = ["analyze_series", "inspect_series", "split_noise"]

#: The analyses an inspection can reuse. One takes about a megabyte.
_RECENT = RecentAnalyses[QAAnalysis](limit=12)


def _scan(nifti: bytes, sidecar: bytes | None, stem: str) -> QAScan:
    return scan_from_bytes(
        nifti, sidecar, name=scan_name(stem), sidecar_name=f"{stem}.json"
    )


def analyze_series(
    nifti: bytes,
    sidecar: bytes | None,
    *,
    stem: str,
    settings: AnalysisSettings | None = None,
) -> SeriesReport | SeriesFailure:
    """Decode, analyze and render one series; a failure is returned, not raised.

    `stem` names the series: the scan is `<stem>.nii.gz` and its sidecar
    `<stem>.json` in warnings, errors, provenance and the page title.
    `sidecar` is None when the series has none. `settings` defaults to
    `AnalysisSettings()`.
    """
    scan_file = scan_name(stem)

    def analyzed(scan: QAScan) -> QAAnalysis:
        analysis = fmriqa.analyze(scan, settings, name=scan_file, source=scan_file)
        if settings is None:
            _RECENT.put(digest(nifti, sidecar), analysis)
        return analysis

    return run_series(
        stem,
        decode=lambda: _scan(nifti, sidecar, stem),
        analyze=analyzed,
        render=lambda analysis: render_run_page(analysis, title=stem),
        record=metric_record,
    )


def inspect_series(
    nifti: bytes, sidecar: bytes | None, *, stem: str
) -> QAAnalysis | SeriesFailure:
    """Return the analysis `analyze_series` made of these bytes, or make it again."""
    return _RECENT.get_or_make(
        digest(nifti, sidecar), lambda: analyze_series(nifti, sidecar, stem=stem)
    )


def split_noise(
    high: tuple[bytes, bytes | None], low: tuple[bytes, bytes | None]
) -> HiLoResult:
    """Split the noise of a high and a low flip-angle run of one session.

    Each run is its NIfTI's bytes and its sidecar's. See `fmriqa.hilo.run_hilo`,
    which raises `IncompatibleScansError` for runs that differ in more than the
    flip angle.
    """
    return run_hilo(_scan(*high, "high"), _scan(*low, "low"))
