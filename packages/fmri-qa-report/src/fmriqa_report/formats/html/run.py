"""Compose one self-contained, offline HTML page from a completed analysis file.

The stylesheet and the review script are inlined and every figure is embedded as
a ``data:`` URI, so the page opens from ``file://`` with no network or sibling
asset. A physicist can double-click it, email it or drop it into their own
website.
"""

import math
from pathlib import Path
from string import Template

import mrqa_report_kit as kit

from fmriqa.analysis import Measurements, QAAnalysis

from ...content import METRIC_DOCS, MetricDoc
from ...summary import (
    acquisition_line,
    acquisition_notes,
    acquisition_remark,
    device_line,
    package_version,
    provenance_line,
)
from ...theme import DEFAULT_THEME, Theme
from . import resources
from .figures import FigureSection, RenderedFigure, render_figures

__all__ = ["render_run_page"]


_UNAVAILABLE = "Unavailable — estimator unresolved"


def render_run_page(
    analysis: QAAnalysis,
    *,
    title: str | None = None,
    report_version: str | None = None,
    theme: Theme = DEFAULT_THEME,
) -> str:
    """Return one complete, self-contained HTML document for ``analysis``.

    The page needs no companion file. It reads and prints in full without
    scripts; the one it carries lets an inspector add remarks.
    """
    page_title = (
        title or analysis.provenance.scan or Path(analysis.provenance.source).name
    )
    version = report_version or package_version()
    rendered_figures = render_figures(analysis, theme=theme)
    figures_image, figures_stability = _figures(rendered_figures)
    values = {
        "title": kit.escape(page_title),
        "stylesheet": resources.read_stylesheet(),
        "controls": kit.controls(),
        "review": kit.review_script(),
        "subline": _subline(analysis),
        "idblock": _idblock(analysis),
        "nav": _nav(),
        "metrics": _metrics(analysis),
        "simulated": _SIMULATED_NOTICE if analysis.provenance.simulated else "",
        "notices": _notices(analysis),
        "acquisition": _acquisition(analysis),
        "figures_image": figures_image,
        "figures_stability": figures_stability,
        "methods": _methods(),
        "provenance": _provenance(analysis, version),
    }
    template = Template(resources.read_resource(resources.RUN_TEMPLATE))
    return template.substitute(values)


def _subline(analysis: QAAnalysis) -> str:
    return kit.escape(acquisition_line(analysis))


def _idblock(analysis: QAAnalysis) -> str:
    prov = analysis.provenance
    rows = (
        ("Scanner", device_line(prov) or "Unknown"),
        ("Coil", prov.coil or "Unknown"),
        ("Acquired", prov.datetime or "Unknown"),
    )
    return kit.id_block(rows)


def _nav() -> str:
    return kit.nav_links(
        [
            ("#metrics", "Metrics"),
            ("#figures", "Figures"),
            ("#acquisition", "Acquisition"),
            ("#methods", "Definitions"),
            ("#provenance", "Provenance"),
        ]
    )


_SIMULATED_NOTICE = (
    '<p class="note alert"><span class="pill warn">Simulated</span> '
    "<strong>These images are not from a scanner.</strong> They were made by a "
    "phantom simulator, so they say nothing about any equipment.</p>"
)


def _notices(analysis: QAAnalysis) -> str:
    notes, remark = acquisition_notes(analysis), acquisition_remark(analysis)
    quiet = f'<p class="note">{kit.escape(remark)}</p>' if remark else ""
    if notes:
        return (
            '<p class="note alert"><span class="pill warn">Warning</span> '
            "<strong>Localization or clipping warning.</strong> "
            f"{kit.escape(notes)}</p>{quiet}"
        )
    return (
        quiet
        or '<p class="note">No localization or clipping warnings were recorded.</p>'
    )


def _metrics(analysis: QAAnalysis) -> str:
    measurements = analysis.measurements
    return "\n".join(_metric_tile(doc, measurements) for doc in METRIC_DOCS)


def _metric_tile(doc: MetricDoc, measurements: Measurements) -> str:
    value = doc.value(measurements)
    if math.isfinite(value):
        unit = doc.unit_for(measurements)
        number = doc.number(measurements)
        value_html = f"{number}<small>{kit.escape(unit)}</small>" if unit else number
        note_html = kit.escape(doc.definition)
    else:
        value_html = "—"
        note_html = (
            f'<span class="pill muted">{kit.escape(_UNAVAILABLE)}</span> '
            f"{kit.escape(doc.definition)}"
        )
    return (
        f'<div class="tile metric" id="metric-{kit.escape(doc.name)}">'
        f'<span class="k">{kit.escape(doc.label)}</span>'
        f'<span class="v num">{value_html}</span>'
        f'<span class="n">{note_html}</span></div>'
    )


def _acquisition(analysis: QAAnalysis) -> str:
    settings = analysis.settings
    provenance = analysis.provenance
    rows = (
        ("Acquisition", acquisition_line(analysis)),
        (
            "Scanner and acquisition details",
            provenance_line(provenance) or "Unknown",
        ),
        ("Series", _unknown(provenance.series)),
        ("Trimmed frames", _unknown(provenance.n_trimmed)),
        ("Recorded PE direction", _unknown(provenance.pe_dir)),
        ("Trim duration", f"{settings.trim_sec:g} s"),
        ("Detrend method", settings.detrend),
        ("Detrend order", _unknown(settings.detrend_order)),
        ("ROI center", settings.center),
        ("ROI width", f"{settings.roi_size} voxels"),
        (
            "Phase-encode axis set for this analysis",
            "None"
            if settings.pe_axis_override is None
            else f"Axis {settings.pe_axis_override}",
        ),
    )
    return "\n".join(kit.kv_row(label, value) for label, value in rows)


def _figure(rendered: RenderedFigure) -> str:
    asset = rendered.asset
    return kit.figure(asset.name, asset.title, asset.description, rendered.svg)


def _figures(rendered_figures: tuple[RenderedFigure, ...]) -> tuple[str, str]:
    def section_html(section: FigureSection) -> str:
        return "\n".join(
            _figure(rendered)
            for rendered in rendered_figures
            if rendered.asset.section == section
        )

    return section_html("image"), section_html("stability")


def _methods() -> str:
    return "\n".join(
        f'<details class="method"><summary>{kit.escape(doc.label)}</summary>'
        f"<p><strong>Definition:</strong> {kit.escape(doc.definition)}</p>"
        f"<p><strong>Method:</strong> {kit.escape(doc.method)}</p></details>"
        for doc in METRIC_DOCS
    )


def _provenance(analysis: QAAnalysis, report_version: str) -> str:
    provenance = analysis.provenance
    rows = (
        ("Source", provenance.source or "Unknown"),
        ("Scan name", provenance.scan or "Unknown"),
        ("Acquired at", provenance.datetime or "Unknown"),
        ("Analyzed at", provenance.created or "Unknown"),
        (
            "Analysis software",
            f"fmri-qa-core {provenance.core_version}"
            if provenance.core_version
            else "Unknown",
        ),
        ("Analysis file version", str(analysis.schema_version)),
        (
            "Report software",
            f"fmri-qa-report {report_version}" if report_version else "Unknown",
        ),
    )
    return "\n".join(kit.kv_row(label, value) for label, value in rows)


def _unknown(value: object | None) -> object:
    return "Unknown" if value is None else value
