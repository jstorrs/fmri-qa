"""Self-contained SVG figures for one rendered QA run.

``render_figures`` renders the fixed image and stability figure set of a
completed :class:`fmriqa.analysis.QAAnalysis` as standalone SVG documents in
memory. A run page embeds each as a ``data:`` URI, so nothing is written to
disk. Rendering only draws values already in the analysis file.
"""

import io
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import matplotlib
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from fmriqa.analysis import QAAnalysis

from ...panels.images import (
    fluctuation_noise_panel,
    ghost_panel,
    sfnr_panel,
    signal_panel,
    static_noise_panel,
)
from ...panels.timeseries import (
    plot_com,
    plot_fig,
    plot_motion,
    plot_outliers,
    plot_psf,
    plot_rdc,
    plot_residual,
    plot_signal,
    plot_spectrum,
    plot_weisskoff,
)
from ...theme import DEFAULT_THEME, Theme

__all__ = [
    "FIGURE_ASSETS",
    "FigureAsset",
    "FigureSection",
    "RenderedFigure",
    "render_figures",
]


_PLOT_FIGSIZE = (6.4, 4.0)
_SVG_HASHSALT = "fmriqa-report"

#: The report section a figure fills.
type FigureSection = Literal["image", "stability"]


@dataclass(frozen=True, slots=True)
class FigureAsset:
    """One fixed figure's identity, caption text and the report section it fills."""

    name: str
    title: str
    description: str
    section: FigureSection


@dataclass(frozen=True, slots=True)
class RenderedFigure:
    """One figure's identity together with its complete standalone SVG document."""

    asset: FigureAsset
    svg: bytes


type _Builder = Callable[[QAAnalysis, Theme], Figure]


def _plot(draw: Callable[[QAAnalysis, Axes, Theme], object]) -> _Builder:
    """Return a builder that draws one plot onto a fresh figure of the plot size."""
    return lambda analysis, theme: plot_fig(
        lambda ax: draw(analysis, ax, theme), _PLOT_FIGSIZE
    )


# Each figure's identity and caption sit beside the function that builds it, in
# render order, so the two cannot drift apart.
_FIGURES: tuple[tuple[FigureAsset, _Builder], ...] = (
    (
        FigureAsset(
            name="signal",
            title="Signal",
            description="Mean phantom signal with the phantom outline and summary ROI.",
            section="image",
        ),
        signal_panel,
    ),
    (
        FigureAsset(
            name="sfnr",
            title="SFNR",
            description=(
                "Voxelwise signal-to-fluctuation-noise ratio with the summary ROI."
            ),
            section="image",
        ),
        sfnr_panel,
    ),
    (
        FigureAsset(
            name="fluctuation_noise",
            title="Fluctuation noise",
            description=(
                "Log-scaled temporal fluctuation-noise image with phantom and ROI "
                "overlays."
            ),
            section="image",
        ),
        fluctuation_noise_panel,
    ),
    (
        FigureAsset(
            name="static_noise",
            title="Static noise",
            description="Odd-even static-noise image with the summary ROI.",
            section="image",
        ),
        static_noise_panel,
    ),
    (
        FigureAsset(
            name="ghost_regions",
            title="N/2 ghost regions",
            description=(
                "Mean image with the phase-encode and readout ghost sampling regions."
            ),
            section="image",
        ),
        ghost_panel,
    ),
    (
        FigureAsset(
            name="weisskoff",
            title="Weisskoff curve",
            description=(
                "Measured coefficient of variation by ROI width against the ideal "
                "reference."
            ),
            section="stability",
        ),
        _plot(
            lambda a, ax, t: plot_weisskoff(
                ax, a.curves.weisskoff, a.measurements.rdc, theme=t
            )
        ),
    ),
    (
        FigureAsset(
            name="rdc",
            title="Decorrelation factor by ROI width",
            description=(
                "Measured decorrelation factor by ROI width against the ideal "
                "reference."
            ),
            section="stability",
        ),
        _plot(lambda a, ax, t: plot_rdc(ax, a.curves.weisskoff, theme=t)),
    ),
    (
        FigureAsset(
            name="roi_signal",
            title="ROI mean signal",
            description="ROI mean signal over time with its fitted trend.",
            section="stability",
        ),
        _plot(lambda a, ax, t: plot_signal(ax, a.curves, theme=t)),
    ),
    (
        FigureAsset(
            name="roi_residual",
            title="ROI residual",
            description="Detrended ROI mean residual over time.",
            section="stability",
        ),
        _plot(
            lambda a, ax, t: plot_residual(
                ax, a.curves, tc_outlier=a.measurements.tc_outlier, theme=t
            )
        ),
    ),
    (
        FigureAsset(
            name="spectrum",
            title="Residual spectrum",
            description="Magnitude spectrum of the detrended ROI residual.",
            section="stability",
        ),
        _plot(
            lambda a, ax, t: plot_spectrum(
                ax, a.curves, spec_outlier=a.measurements.spec_outlier, theme=t
            )
        ),
    ),
    (
        FigureAsset(
            name="outliers",
            title="Outlier fraction",
            description="Per-volume fraction of outlier voxels over time.",
            section="stability",
        ),
        _plot(lambda a, ax, t: plot_outliers(ax, a.curves, theme=t)),
    ),
    (
        FigureAsset(
            name="motion",
            title="In-plane motion",
            description="Registration translation and strain estimates over time.",
            section="stability",
        ),
        _plot(lambda a, ax, t: plot_motion(ax, a.curves, theme=t)),
    ),
    (
        FigureAsset(
            name="center_of_mass",
            title="Whole-slice center of mass",
            description="Whole-slice center-of-mass deviation over time.",
            section="stability",
        ),
        _plot(lambda a, ax, t: plot_com(ax, a.curves, theme=t)),
    ),
    (
        FigureAsset(
            name="psf",
            title="Directional point-spread function",
            description="Empirical and Gaussian directional point-spread profiles.",
            section="stability",
        ),
        _plot(lambda a, ax, t: plot_psf(ax, a.curves.psf, theme=t)),
    ),
)

# Module scope lets the HTML composer use this inventory without duplicating
# the fourteen figure identities.
#: Every figure of the report, in render order; each asset names its own section.
FIGURE_ASSETS: tuple[FigureAsset, ...] = tuple(asset for asset, _ in _FIGURES)


def render_figures(
    analysis: QAAnalysis, *, theme: Theme = DEFAULT_THEME
) -> tuple[RenderedFigure, ...]:
    """Render the fixed inventory as self-contained SVG documents, in order.

    Rendering happens inside a local matplotlib ``rc_context``, with no backend
    selection and no pyplot. Figures use the object API, so nothing global holds
    them and they are freed with their references.
    """
    with matplotlib.rc_context(
        {
            **theme.rc_params(),
            "svg.image_inline": True,
            "svg.hashsalt": _SVG_HASHSALT,
        }
    ):
        rendered = []
        for asset, build in _FIGURES:
            buffer = io.BytesIO()
            build(analysis, theme).savefig(
                buffer, format="svg", metadata={"Date": None}
            )
            rendered.append(RenderedFigure(asset, buffer.getvalue()))
    return tuple(rendered)
