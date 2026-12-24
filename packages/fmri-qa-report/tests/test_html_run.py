"""The offline per-run HTML report is one self-contained, embedded document."""

import re
from dataclasses import replace
from html.parser import HTMLParser

import mrqa_report_kit as kit
import numpy as np
import pytest

import fmriqa as q
from fmriqa_report.content import METRIC_DOCS
from fmriqa_report.formats.html import resources
from fmriqa_report.formats.html.figures import FIGURE_ASSETS, RenderedFigure
from fmriqa_report.formats.html.run import render_run_page

_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*\Z")


class _Page(HTMLParser):
    """Small structural inspector for the generated page."""

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.attributes: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        self.attributes.append(dict(attrs))


def _tiny_rendered_figures() -> tuple[RenderedFigure, ...]:
    """Return a cheap stand-in inventory for tests not about figure content."""
    return tuple(
        RenderedFigure(asset, f"<?xml version='1.0'?><svg>{asset.name}</svg>".encode())
        for asset in FIGURE_ASSETS
    )


@pytest.fixture(scope="module")
def standalone_page(analysis) -> str:
    """One real rendering, shared across read-only tests."""
    return render_run_page(analysis, title="Test run", report_version="report-test")


def test_run_page_contains_complete_offline_report_content(standalone_page) -> None:
    page = standalone_page
    parsed = _Page()
    parsed.feed(page)

    assert "Test run" in page
    assert "fMRI QA run report · TR " in page
    assert 'class="eyebrow"' not in page
    assert {
        "header",
        "main",
        "nav",
        "section",
        "figure",
        "details",
        "table",
        "dl",
    } <= set(parsed.tags)
    assert page.count('class="tile metric"') == len(METRIC_DOCS) == 15
    assert page.count('class="fig"') == len(FIGURE_ASSETS) == 14
    assert "Image diagnostics" in page and "Temporal and spatial diagnostics" in page
    assert "Definitions and methods" in page
    assert "Analysis software" in page and "Analysis file version" in page
    assert "Report software</th><td>fmri-qa-report report-test" in page
    assert "Trim duration" in page and "Detrend order" in page
    assert "ROI width" in page
    assert "Phase-encode axis set for this analysis</th><td>None" in page
    assert "Resolved detrend" not in page and "axis override" not in page
    assert "These values are descriptive." in page
    assert page.count("acceptance thresholds") == 1
    assert "<footer" not in page


def test_run_page_orders_its_sections_results_figures_settings_methods_provenance(
    standalone_page,
) -> None:
    page = standalone_page

    assert (
        page.index('id="metrics"')
        < page.index('id="figures"')
        < page.index('id="acquisition"')
        < page.index('id="methods"')
        < page.index('id="provenance"')
    )
    assert (
        page.index('href="#metrics"')
        < page.index('href="#figures"')
        < page.index('href="#acquisition"')
        < page.index('href="#methods"')
        < page.index('href="#provenance"')
    )


def test_run_page_says_there_were_no_warnings_in_a_sentence_not_a_pill(
    standalone_page,
) -> None:
    page = standalone_page

    assert "No localization or clipping warnings were recorded." in page
    assert "None recorded" not in page


def test_figure_alt_text_is_the_title_not_the_visible_caption_sentence(
    standalone_page,
) -> None:
    """A screen reader must not read the description twice.

    It must not appear as both `alt` and the figcaption text beside it.
    """
    page = standalone_page
    parsed = _Page()
    parsed.feed(page)

    alt_values = {attrs["alt"] for attrs in parsed.attributes if "alt" in attrs}
    for asset in FIGURE_ASSETS:
        assert f'alt="{asset.title}"' in page
        assert f'alt="{asset.description}"' not in page
    assert alt_values == {asset.title for asset in FIGURE_ASSETS}


def test_run_page_offers_a_scriptless_enlarge_target_for_every_figure(
    standalone_page,
) -> None:
    page = standalone_page
    parsed = _Page()
    parsed.feed(page)

    for asset in FIGURE_ASSETS:
        assert f'id="fig-{asset.name}"' in page
        # the image is the enlarge link, and a link over it closes and returns
        # to the figure it came from
        assert re.search(rf'<a [^>]*href="#fig-{asset.name}"[^>]*><img ', page)
        assert f'id="plate-{asset.name}"' in page
        assert f'<a class="zoom close" href="#plate-{asset.name}"' in page

    href_values = [
        value for attributes in parsed.attributes if (value := attributes.get("href"))
    ]
    assert href_values
    assert all(value.startswith("#") for value in href_values)


def test_run_page_ids_are_unique_and_every_internal_reference_resolves(
    standalone_page,
) -> None:
    page = standalone_page
    parsed = _Page()
    parsed.feed(page)

    ids = [value for attrs in parsed.attributes if (value := attrs.get("id"))]
    assert ids
    assert len(ids) == len(set(ids))
    assert all(_ID.match(value) for value in ids)

    id_set = set(ids)
    for attrs in parsed.attributes:
        href = attrs.get("href")
        if href and href.startswith("#"):
            assert href[1:] in id_set
        labelledby = attrs.get("aria-labelledby")
        if labelledby:
            assert all(ref in id_set for ref in labelledby.split())


def test_run_page_is_self_contained(standalone_page) -> None:
    page = standalone_page
    parsed = _Page()
    parsed.feed(page)

    assert "<style" in page and "<link" not in page
    assert page.count("data:image/svg+xml;base64,") == len(FIGURE_ASSETS) == 14
    image_sources = [
        attributes["src"] for attributes in parsed.attributes if "src" in attributes
    ]
    assert image_sources
    assert all(
        src is not None and src.startswith("data:image/svg+xml;base64,")
        for src in image_sources
    )
    link_values = [
        value
        for attributes in parsed.attributes
        for key in ("href", "src")
        if (value := attributes.get(key)) is not None
    ]
    assert not any(
        value.startswith(("http://", "https://", "//")) for value in link_values
    )
    assert not any("figures/" in value for value in link_values)
    assert "http://" not in page and "https://" not in page
    assert len(page) < 4_000_000


def test_run_page_carries_only_the_review_script_and_no_event_handlers(
    standalone_page,
) -> None:
    script = f"<script>{kit.review_script()}</script>"
    assert standalone_page.count(script) == 1
    page = standalone_page.replace(script, "")
    parsed = _Page()
    parsed.feed(page)

    assert "script" not in parsed.tags
    assert "<script" not in page.lower()
    attribute_names = {name for attributes in parsed.attributes for name in attributes}
    assert not any(name.lower().startswith("on") for name in attribute_names)
    assert re.search(r"\son[a-z]+\s*=", page) is None


def test_run_page_offers_a_summary_print_layout_without_scripts(
    standalone_page,
) -> None:
    page = standalone_page
    assert page.index("</nav>") < page.index(kit.controls()) < page.index("<main")
    assert "Summary" in kit.controls()


def test_every_top_level_section_can_take_an_inspector_remark(standalone_page) -> None:
    """The review script labels each remark with the section's own heading."""
    main = standalone_page[standalone_page.index("<main") :]
    sections = re.findall(r'^    <section id="(\w+)"', main, flags=re.MULTILINE)
    assert sections == ["metrics", "figures", "acquisition", "methods", "provenance"]
    assert all(f'<h2 id="{name}-h"' in main for name in sections)


def test_run_page_is_byte_reproducible(analysis) -> None:
    first = render_run_page(analysis, title="Test run", report_version="report-test")
    second = render_run_page(analysis, title="Test run", report_version="report-test")

    assert first == second


def test_a_blank_scan_with_an_unresolved_rdc_still_renders() -> None:
    """Every panel must degrade to a page, not an exception, on a degenerate run."""
    analysis = q.analyze(
        q.QAScan(data=np.zeros((16, 16, 1, 10)), tr=2.0, pe_axis=1),
        q.AnalysisSettings(roi_size=3, trim_sec=0, detrend_order=0),
    )
    assert not np.isfinite(analysis.curves.weisskoff.rdc).any()
    page = render_run_page(analysis, title="blank", report_version="report-test")
    assert "Unavailable — estimator unresolved" in page


def test_run_page_marks_nonfinite_values_and_analysis_warnings(
    analysis, monkeypatch
) -> None:
    monkeypatch.setattr(
        "fmriqa_report.formats.html.run.render_figures",
        lambda _analysis, **_kwargs: _tiny_rendered_figures(),
    )
    measurements = replace(
        analysis.measurements,
        snr=float("nan"),
        sfnr=float("inf"),
        rdc=float("-inf"),
        phantom_mask_ok=False,
        phantom_fraction=0.7,
        phantom_contrast=1.4,
        clipped_any=True,
        clipped_kept=True,
        n_clipped_kept=2,
        n_clipped_pre=1,
        clip_ceiling=4095.0,
        clip_bits=12,
    )
    page = render_run_page(replace(analysis, measurements=measurements))

    assert page.count("Unavailable — estimator unresolved") >= 3
    assert (
        page.count('<span class="pill muted">Unavailable — estimator unresolved</span>')
        >= 3
    )
    assert (
        'id="metric-snr"><span class="k">SNR</span><span class="v num">—</span>' in page
    )
    assert "BAD PHANTOM MASK (70% of frame, 1.4× contrast)" in page
    assert "CLIP 2 in analyzed data (+1 in dropped volumes) @ 4095 (12-bit)" in page


def test_run_page_puts_metric_units_in_small_and_leaves_bare_numbers(
    standalone_page, analysis
) -> None:
    page = standalone_page
    measurements = analysis.measurements
    # "ghost" always carries a "%" unit and "SNR" never does. Pick by label so
    # the test names what it expects.
    unit_bearing = next(doc for doc in METRIC_DOCS if doc.label == "ghost")
    dimensionless = next(doc for doc in METRIC_DOCS if doc.label == "SNR")
    number = unit_bearing.number(measurements)
    assert f"{number}<small>%</small>" in page
    assert f'<span class="v num">{dimensionless.number(measurements)}</span>' in page


def test_run_page_handles_missing_metadata_without_inventing_acquisition_time(
    bare_analysis, monkeypatch
) -> None:
    monkeypatch.setattr(
        "fmriqa_report.formats.html.run.render_figures",
        lambda _analysis, **_kwargs: _tiny_rendered_figures(),
    )
    page = render_run_page(bare_analysis)

    assert "Scanner</dt><dd>Unknown" in page
    assert "Coil</dt><dd>Unknown" in page
    assert "Acquired</dt><dd>Unknown" in page
    assert "Acquired at</th><td>Unknown" in page
    assert "Analyzed at</th><td>" in page
    assert "Scanner and acquisition details</th><td>Unknown" in page
    assert "Series</th><td>Unknown" in page
    assert f"Trimmed frames</th><td>{bare_analysis.provenance.n_trimmed}" in page
    assert "Recorded PE direction</th><td>Unknown" in page


def test_run_page_escapes_hostile_metadata_and_long_text(analysis, monkeypatch) -> None:
    monkeypatch.setattr(
        "fmriqa_report.formats.html.run.render_figures",
        lambda _analysis, **_kwargs: _tiny_rendered_figures(),
    )
    hostile = '<script>alert("x")</script>'
    long_source = f"{hostile}/" + "very-long-source-" * 40
    provenance = replace(analysis.provenance, scan=hostile, source=long_source)
    page = render_run_page(
        replace(analysis, provenance=provenance),
        title=hostile,
    )
    parsed = _Page()
    parsed.feed(page)

    assert hostile not in page
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in page
    assert parsed.tags.count("script") == 1  # the review's own
    assert "very-long-source-" in page


def test_run_template_and_stylesheet_are_packaged_resources() -> None:
    assert resources.read_resource(resources.RUN_TEMPLATE)
    assert resources.read_resource(resources.STYLESHEET)


def test_run_page_refuses_a_stylesheet_that_could_break_out_of_its_style_block(
    analysis, monkeypatch
) -> None:
    monkeypatch.setattr(
        "fmriqa_report.formats.html.run.render_figures",
        lambda _analysis, **_kwargs: _tiny_rendered_figures(),
    )

    original_read_resource = resources.read_resource

    def hostile_resource(name: str) -> str:
        if name == resources.STYLESHEET:
            return "body {} </style><script>alert(1)</script>"
        return original_read_resource(name)

    monkeypatch.setattr(
        "fmriqa_report.formats.html.resources.read_resource", hostile_resource
    )

    with pytest.raises(ValueError, match="style"):
        render_run_page(analysis)


def test_run_stylesheet_downloads_no_font_and_keeps_to_its_sizes() -> None:
    css = resources.read_stylesheet()
    assert set(re.findall(r"font-size:\s*([0-9.]+)px", css)) <= {
        "30",
        "26",
        "20",
        "17",
        "15",
        "14",
        "12.5",
        "11.5",
    }
    assert "text-transform" not in css
    assert "@font-face" not in css  # IBM Plex where installed, else the system's
    metric_key_rule = ".tile.metric .k{font-family:ui-monospace,monospace}"
    assert metric_key_rule in css
    assert "monospace" not in css.replace(metric_key_rule, "")


def test_run_stylesheet_spells_no_color_outside_its_tokens_but_the_white_plate() -> (
    None
):
    css = resources.read_stylesheet()
    rest = re.sub(r":root\{[^}]*\}", "", css)
    assert set(re.findall(r"#[0-9a-fA-F]{3,8}\b", rest)) <= {"#fff"}
    # On screen the page lies on a grey ground, with a shadow.
    rest = rest.replace("rgba(0,0,0,.14)", "")
    assert not re.search(r"\b(?:rgba?|hsla?)\(", rest)


def test_a_simulated_scan_says_so_before_its_metrics(analysis, monkeypatch) -> None:
    monkeypatch.setattr(
        "fmriqa_report.formats.html.run.render_figures",
        lambda *a, **k: _tiny_rendered_figures(),
    )
    words = "These images are not from a scanner."
    assert words not in render_run_page(analysis)

    provenance = replace(analysis.provenance, simulated=True)
    page = render_run_page(replace(analysis, provenance=provenance))
    assert 0 < page.index(words) < page.index('id="metrics"')
