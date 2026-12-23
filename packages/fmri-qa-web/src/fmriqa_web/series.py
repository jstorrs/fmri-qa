"""Analyze one converted series from bytes, and render its report page.

The page hands over a NIfTI's bytes and its sidecar's and gets back a
`SeriesReport` or a `SeriesFailure`. One series' failure is a value, so a batch
carries on past it, as `fmriqa_launcher.session` does. This mirrors the
launcher's `_publish_series` without its files.
"""

from mrqa_scan_kit.page.series import (
    SeriesFailure,
    SeriesReport,
    run_series,
    scan_name,
)

import fmriqa
from fmriqa import AnalysisSettings
from fmriqa.analysis.record import metric_record
from fmriqa_io.decode import scan_from_bytes
from fmriqa_report.formats.html.run import render_run_page

__all__ = ["analyze_series"]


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
    return run_series(
        stem,
        decode=lambda: scan_from_bytes(
            nifti, sidecar, name=scan_file, sidecar_name=f"{stem}.json"
        ),
        analyze=lambda scan: fmriqa.analyze(
            scan, settings, name=scan_file, source=scan_file
        ),
        render=lambda analysis: render_run_page(analysis, title=stem),
        record=metric_record,
    )
