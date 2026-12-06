"""The format-agnostic panels, and the package's import-time manners."""

import os
import subprocess
import sys
from dataclasses import replace

import numpy as np
import pytest


def test_importing_the_package_leaves_the_matplotlib_backend_alone() -> None:
    """A library must not change a process-global its importer chose.

    `fmriqa_report` used to call `matplotlib.use("Agg")` at import time,
    overriding the backend the importing process had selected (e.g. a
    notebook's inline backend). This runs in a fresh interpreter with a
    non-default, display-free backend set via `MPLBACKEND`, so the probe is
    unaffected by what other tests did to `matplotlib`'s global state.
    """
    code = (
        "import matplotlib\n"
        "before = matplotlib.get_backend()\n"
        "import fmriqa_report\n"
        "after = matplotlib.get_backend()\n"
        "print(before)\n"
        "print(after)\n"
    )
    env = dict(os.environ, MPLBACKEND="svg")
    result = subprocess.run(  # noqa: S603 - fixed literal script, not untrusted input
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    before, after = result.stdout.strip().splitlines()
    assert before.lower() == after.lower() == "svg"


@pytest.mark.parametrize(
    ("values", "maximum", "upper", "unresolved"),
    [
        pytest.param([np.nan, np.nan, np.nan], None, 4.5, 3, id="nan-only"),
        pytest.param([np.inf, -np.inf, np.inf], None, 4.5, 3, id="inf-only"),
        pytest.param([2.0, np.nan, np.inf], 2.0, 3.0, 2, id="mixed"),
        pytest.param([0.0, 0.0, 0.0], 0.0, 4.5, 0, id="zero"),
        pytest.param([1.0, 2.0, 3.0], 3.0, 4.5, 0, id="ordinary"),
    ],
)
def test_rdc_panel_uses_finite_limits(values, maximum, upper, unresolved) -> None:
    from matplotlib.figure import Figure

    from fmriqa.analysis import WeisskoffCurve
    from fmriqa_report.panels.timeseries import plot_rdc

    widths = np.arange(1.0, 4.0)
    rdc = np.array(values)
    wk = WeisskoffCurve(roi_sizes=widths, cv=rdc, cv_ideal=widths, rdc=rdc)
    ax = Figure().add_subplot(111)
    plot_rdc(ax, wk)

    assert ax.get_ylim() == (0.0, upper)
    np.testing.assert_array_equal(ax.lines[0].get_ydata(), rdc)
    np.testing.assert_array_equal(ax.lines[1].get_ydata(), widths)
    if maximum is None:
        assert len(ax.lines) == 2
    else:
        assert len(ax.lines) == 3
        np.testing.assert_array_equal(ax.lines[2].get_ydata(), [maximum, maximum])
    assert [t.get_text() for t in ax.texts] == (
        [f"{unresolved}/3 points unresolved"] if unresolved else []
    )


@pytest.mark.parametrize("failed", [0, 1, 38])
def test_motion_panel_marks_unresolved_frames(analysis, failed) -> None:
    from matplotlib.figure import Figure

    from fmriqa_report.panels.timeseries import plot_motion

    translation = np.zeros_like(analysis.curves.translation)
    translation[:failed] = np.nan
    curves = replace(
        analysis.curves,
        translation=translation,
        scale_pct=np.zeros_like(analysis.curves.scale_pct),
        shear_pct=np.zeros_like(analysis.curves.shear_pct),
    )
    ax = Figure().add_subplot(111)
    plot_motion(ax, curves)
    assert [t.get_text() for t in ax.texts] == (
        [f"{failed}/38 frames unresolved"] if failed else []
    )


def test_outlier_panel_shows_measured_percentages_without_a_chance_line(
    analysis,
) -> None:
    from matplotlib.figure import Figure

    from fmriqa_report.panels.timeseries import plot_outliers

    fractions = np.linspace(0.0, 0.02, analysis.curves.time.size)
    curves = replace(analysis.curves, outlier_fraction=fractions)
    ax = Figure().add_subplot(111)
    plot_outliers(ax, curves)

    assert len(ax.lines) == 1
    np.testing.assert_array_equal(ax.lines[0].get_xdata(), curves.time)
    np.testing.assert_array_equal(ax.lines[0].get_ydata(), 100.0 * fractions)
    assert ax.get_legend() is None
    assert ax.get_ylabel() == "outliers (%)"


def test_psf_panel_draws_its_two_directions_in_the_theme_colors(analysis) -> None:
    from matplotlib.figure import Figure

    from fmriqa_report.panels.timeseries import plot_psf
    from fmriqa_report.theme import Theme

    ax = Figure().add_subplot(111)
    plot_psf(
        ax,
        analysis.curves.psf,
        theme=Theme(panel_accent="#010203", panel_secondary="#040506"),
    )

    assert {line.get_color() for line in ax.get_lines()} == {"#010203", "#040506"}


def test_image_panels_outline_the_roi_solid_and_the_phantom_dashed_in_the_overlay(
    analysis,
) -> None:
    from matplotlib.colors import to_hex
    from matplotlib.patches import Rectangle

    from fmriqa_report.panels.images import signal_panel
    from fmriqa_report.theme import Theme

    ax = signal_panel(analysis, Theme(panel_overlay="#0a0b0c")).axes[0]
    (roi,) = [patch for patch in ax.patches if isinstance(patch, Rectangle)]
    (hull,) = ax.get_lines()

    assert to_hex(roi.get_edgecolor()) == "#0a0b0c"
    assert to_hex(hull.get_color()) == "#0a0b0c"
    assert roi.get_linestyle() == "solid"
    assert hull.get_linestyle() == "--"


@pytest.mark.parametrize("builder", ["signal_panel", "ghost_panel"])
def test_image_panels_draw_no_axis_frame_under_the_theme(analysis, builder) -> None:
    import matplotlib

    from fmriqa_report.panels import images
    from fmriqa_report.theme import DEFAULT_THEME

    with matplotlib.rc_context(DEFAULT_THEME.rc_params()):
        ax = getattr(images, builder)(analysis, DEFAULT_THEME).axes[0]

    assert not any(spine.get_visible() for spine in ax.spines.values())


def test_ghost_legend_keeps_a_box_so_its_labels_read_over_the_image(analysis) -> None:
    import matplotlib

    from fmriqa_report.panels.images import ghost_panel
    from fmriqa_report.theme import DEFAULT_THEME

    assert analysis.images.ghost is not None
    with matplotlib.rc_context(DEFAULT_THEME.rc_params()):
        ax = ghost_panel(analysis, DEFAULT_THEME).axes[0]

    legend = ax.get_legend()
    assert legend is not None
    assert legend.get_frame_on() is True


def test_motion_panel_tells_its_five_traces_apart_by_color_and_line_style(
    analysis,
) -> None:
    import matplotlib
    from matplotlib.figure import Figure

    from fmriqa_report.panels.timeseries import plot_motion
    from fmriqa_report.theme import Theme

    accent, secondary = "#010203", "#040506"
    theme = Theme(panel_accent=accent, panel_secondary=secondary)
    with matplotlib.rc_context(theme.rc_params()):
        fig = Figure()
        ax = fig.add_subplot(111)
        plot_motion(ax, analysis.curves, theme=theme)
    primary, twin = fig.axes

    traces = {
        line.get_label(): (line.get_color(), line.get_linestyle())
        for axes in (primary, twin)
        for line in axes.get_lines()
        if not line.get_label().startswith("_")
    }
    assert traces == {
        "trans0": (accent, "-"),
        "trans1": (accent, "--"),
        "scale0": (secondary, "-"),
        "scale1": (secondary, "--"),
        "shear": (secondary, ":"),
    }
    assert twin.spines["right"].get_visible()
    assert not primary.spines["right"].get_visible()
    (legend,) = fig.legends
    assert [text.get_text() for text in legend.get_texts()] == list(traces)


def test_com_panel_keys_its_two_traces_once_below_the_plot(analysis) -> None:
    import matplotlib
    from matplotlib.figure import Figure

    from fmriqa_report.panels.timeseries import plot_com
    from fmriqa_report.theme import DEFAULT_THEME

    with matplotlib.rc_context(DEFAULT_THEME.rc_params()):
        fig = Figure()
        ax = fig.add_subplot(111)
        plot_com(ax, analysis.curves, theme=DEFAULT_THEME)

    (legend,) = fig.legends
    assert [text.get_text() for text in legend.get_texts()] == ["com0", "com1"]
    assert ax.get_legend() is None
