"""SVG figures rendered for the offline static HTML report."""

import re
from dataclasses import replace
from xml.etree import ElementTree

import matplotlib
import numpy as np
import pytest
from cycler import cycler

from fmriqa_report.formats.html import figures, resources
from fmriqa_report.theme import DEFAULT_THEME, Theme


def _hrefs_bytes(svg: bytes) -> list[str]:
    root = ElementTree.fromstring(svg)  # noqa: S314
    return [
        value
        for element in root.iter()
        for name, value in element.attrib.items()
        if name.endswith("href")
    ]


@pytest.fixture(scope="module")
def rendered(analysis):
    """One real rendering of the fixed figure inventory, reused across tests."""
    return figures.render_figures(analysis)


def test_render_figures_returns_standalone_svg_documents(rendered) -> None:
    expected_names = (
        "signal",
        "sfnr",
        "fluctuation_noise",
        "static_noise",
        "ghost_regions",
        "weisskoff",
        "rdc",
        "roi_signal",
        "roi_residual",
        "spectrum",
        "outliers",
        "motion",
        "center_of_mass",
        "psf",
    )
    assert tuple(asset.name for asset in figures.FIGURE_ASSETS) == expected_names
    assert len(rendered) == 14
    assert tuple(item.asset for item in rendered) == figures.FIGURE_ASSETS
    for item in rendered:
        assert item.svg.startswith(b"<?xml")
        ElementTree.fromstring(item.svg)  # noqa: S314
        assert all(
            href.startswith(("#", "data:image/", "http://www.w3.org/"))
            for href in _hrefs_bytes(item.svg)
        )


def test_figure_assets_pin_their_report_sections() -> None:
    """The five image panels lead; every plot after them is a stability plot."""
    sections = {asset.name: asset.section for asset in figures.FIGURE_ASSETS}
    assert [name for name, section in sections.items() if section == "image"] == [
        "signal",
        "sfnr",
        "fluctuation_noise",
        "static_noise",
        "ghost_regions",
    ]
    assert [name for name, section in sections.items() if section == "stability"] == [
        "weisskoff",
        "rdc",
        "roi_signal",
        "roi_residual",
        "spectrum",
        "outliers",
        "motion",
        "center_of_mass",
        "psf",
    ]


def test_each_figure_asset_is_built_by_the_function_that_draws_it(analysis) -> None:
    """Every asset's builder draws the figure the asset's name promises."""
    expected_title_prefix = {
        "signal": "signal",
        "sfnr": "SFNR",
        "fluctuation_noise": "fluct noise",
        "static_noise": "static noise",
        "ghost_regions": "N/2 ghost",
        "weisskoff": "Weisskoff",
        "rdc": "RDC vs ROI size",
        "roi_signal": "ROI mean signal",
        "roi_residual": "ROI mean residual",
        "spectrum": "residual spectrum",
        "outliers": "outlier fraction",
        "motion": "in-plane motion",
        "center_of_mass": "center of mass",
        "psf": "PSF",
    }
    with matplotlib.rc_context():
        titles = {
            asset.name: build(analysis, DEFAULT_THEME).axes[0].get_title()
            for asset, build in figures._FIGURES
        }
    assert titles.keys() == expected_title_prefix.keys()
    for name, prefix in expected_title_prefix.items():
        assert titles[name].startswith(prefix), name


def test_render_figures_renders_unknown_ghost_and_unresolved_values(analysis) -> None:
    curves = analysis.curves
    unresolved = replace(
        curves,
        translation=np.full_like(curves.translation, np.nan),
        scale_pct=np.full_like(curves.scale_pct, np.nan),
        shear_pct=np.full_like(curves.shear_pct, np.nan),
        weisskoff=replace(
            curves.weisskoff,
            rdc=np.full_like(curves.weisskoff.rdc, np.nan),
        ),
    )
    changed = replace(
        analysis,
        images=replace(analysis.images, ghost=None),
        curves=unresolved,
        measurements=replace(analysis.measurements, rdc=float("nan")),
    )

    rendered = figures.render_figures(changed)

    assert all(len(item.svg) > 0 for item in rendered)


def test_render_figures_is_byte_reproducible(analysis) -> None:
    first = figures.render_figures(analysis)
    second = figures.render_figures(analysis)

    assert tuple(item.svg for item in first) == tuple(item.svg for item in second)


def test_render_figures_keeps_matplotlib_configuration_local(analysis) -> None:
    before_backend = matplotlib.get_backend()
    before_rc = matplotlib.rcParams.copy()

    figures.render_figures(analysis)

    assert matplotlib.get_backend() == before_backend
    assert matplotlib.rcParams == before_rc


def test_render_figures_forces_inline_images_without_leaking_configuration(
    analysis,
) -> None:
    with matplotlib.rc_context({"svg.image_inline": False}):
        rendered = figures.render_figures(analysis)
        assert matplotlib.rcParams["svg.image_inline"] is False

    assert all(
        any(href.startswith("data:image/") for href in _hrefs_bytes(item.svg))
        for item in rendered[:5]
    )


def test_a_theme_font_family_reaches_the_rc_params() -> None:
    assert "font.family" not in Theme().rc_params()
    assert Theme(panel_font_family="serif").rc_params()["font.family"] == "serif"


def test_the_default_theme_cycles_two_page_colors_without_a_legend_frame() -> None:
    rc = Theme().rc_params()

    assert rc["axes.prop_cycle"].by_key()["color"] == ["#2a78d6", "#eb6834"]
    assert rc["legend.frameon"] is False


def test_each_theme_field_sets_its_own_rc_params() -> None:
    theme = Theme(
        panel_cmap="viridis",
        panel_accent="#000001",
        panel_secondary="#000002",
        panel_overlay="#000003",
        panel_ink="#000004",
        panel_muted="#000005",
        panel_rule="#000006",
        panel_grid="#000007",
        panel_font_family="serif",
    )

    assert theme.rc_params() == {
        "image.cmap": "viridis",
        "axes.prop_cycle": cycler(color=["#000001", "#000002"]),
        "axes.edgecolor": "#000006",
        "axes.labelcolor": "#000004",
        "text.color": "#000004",
        "xtick.color": "#000005",
        "ytick.color": "#000005",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": "#000007",
        "legend.frameon": False,
        "font.family": "serif",
    }


def test_the_default_theme_matches_the_stylesheet_light_tokens() -> None:
    light = re.search(r":root\{([^}]*)\}", resources.read_stylesheet())
    assert light is not None
    tokens = dict(re.findall(r"(--[\w-]+):\s*([^;]+);", light.group(1)))
    theme = Theme()

    assert {
        "--accent": theme.panel_accent,
        "--ink": theme.panel_ink,
        "--ink-3": theme.panel_muted,
        "--rule-2": theme.panel_rule,
        "--rule": theme.panel_grid,
    }.items() <= tokens.items()


def test_a_theme_accent_reaches_the_rendered_motion_figure(analysis) -> None:
    rendered = figures.render_figures(analysis, theme=Theme(panel_accent="#8a1538"))
    (motion,) = [item for item in rendered if item.asset.name == "motion"]

    assert b"#8a1538" in motion.svg
