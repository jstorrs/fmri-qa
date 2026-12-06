"""Phantom-image panels: signal, SFNR, noise and the N/2 ghost overlay.

Each builder takes the analysis and a `Theme` and returns a labeled matplotlib
`Figure`: a square-ish `imshow` panel with the phantom outline and ROI on top,
both in the theme's overlay color. Every image, mask and outline comes
ready-made from the analysis file, so this module only draws, and a format
driver embeds the figures.
"""

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Patch, Rectangle

from fmriqa.analysis import QAAnalysis, RoiBox, SummaryImages
from fmriqa.types import BoolArray, FloatArray

from ..theme import DEFAULT_THEME, Theme

_GHOST_SRC_RGB = (0.20, 0.85, 1.0)  # PE signal source region (cyan)
_GHOST_RGB = (1.0, 0.30, 0.30)  # PE ghost region (red)
_RO_SRC_RGB = (0.45, 1.0, 0.35)  # RO signal source region (green)
_RO_GHOST_RGB = (1.0, 0.72, 0.15)  # RO ghost region (amber)
_INVALID_RGB = (1.0, 0.15, 0.90)  # zeroed image edge, excluded from stats (magenta)

_PANEL_ASPECT = 1.15  # image panel figure height / width
_ROI_LW = 1.3  # ROI outline stroke width, in points
_HULL_LW = 1.0  # phantom hull outline stroke width, in points
# The hull shares the ROI's overlay color, so a dash tells the two apart.
_HULL_DASH = (0, (3, 2))


def _data_per_point(ax: Axes) -> float:
    """Return the length of one typographic point (1/72 in) in axes data units.

    `imshow` uses equal aspect, so x and y share a scale. `apply_aspect`
    finalizes it first, so the measured transform is the one that will render.
    The result is resolution-independent because the figure dpi cancels. Call
    only after the axes position (subplots_adjust) is final.
    """
    ax.apply_aspect()
    (x0, x1) = ax.transData.transform([(0, 0), (1, 0)])[:, 0]
    return float((ax.figure.dpi / 72.0) / abs(x1 - x0))


def _draw_roi(ax: Axes, roi: RoiBox, theme: Theme) -> None:
    """Outline the ROI just outside its pixels so the stroke doesn't cover them.

    The ROI's outer boundary in imshow coordinates runs from `start - 0.5` to
    `stop - 0.5`. A stroke centered on that boundary would spill half its width
    inward and hide the edge pixels. So pad outward by exactly half `_ROI_LW`,
    converted from points to data units via the axes scale. The stroke's inner
    edge then lands on the boundary and every ROI pixel stays visible.
    """
    pad = 0.5 * _ROI_LW * _data_per_point(ax)
    ax.add_patch(
        Rectangle(
            (roi.col0 - 0.5 - pad, roi.row0 - 0.5 - pad),
            (roi.col1 - roi.col0) + 2 * pad,
            (roi.row1 - roi.row0) + 2 * pad,
            edgecolor=theme.panel_overlay,
            facecolor="none",
            lw=_ROI_LW,
        )
    )


def _draw_hull(ax: Axes, hull: FloatArray, theme: Theme) -> None:
    """Stroke the phantom's convex outline, a closed polygon from the analysis file.

    The hull smooths the ragged mask boundary into a convex outline. It arrives
    closed and in plot order (`imshow` maps column -> x and row -> y), so this is
    a plain dashed `plot`. An empty polygon (a phantom too small to have a hull) draws
    nothing.
    """
    if hull.shape[0] < 3:
        return
    ax.plot(
        hull[:, 0], hull[:, 1], color=theme.panel_overlay, lw=_HULL_LW, ls=_HULL_DASH
    )


def _panel_fig(
    img: FloatArray,
    title: str,
    *,
    theme: Theme,
    hull: FloatArray | None = None,
    roi: RoiBox | None = None,
    log: bool = False,
) -> Figure:
    """Build a single labeled image panel as a square-ish figure."""
    fig = Figure(figsize=(2.0, 2.0 * _PANEL_ASPECT))
    ax = fig.add_subplot(111)
    data = np.log(np.clip(img, 1e-9, None)) if log else img
    finite = data[np.isfinite(data)]
    vmin, vmax = np.percentile(finite, [2, 98]) if finite.size else (0, 1)
    ax.imshow(
        data, cmap=theme.panel_cmap, vmin=vmin, vmax=vmax, interpolation="nearest"
    )
    ax.set_xticks([])
    ax.set_yticks([])
    # An image has no axis scale to frame, and with the theme's top and right
    # spines off the rest would draw a stray L around it.
    ax.spines[:].set_visible(False)
    # Fix the axes box before drawing the ROI. Its pad comes from the axes scale
    # (see `_draw_roi`/`_data_per_point`), which subplots_adjust finalizes.
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.90)
    if hull is not None:
        _draw_hull(ax, hull, theme)
    if roi is not None:
        _draw_roi(ax, roi, theme)
    ax.set_title(title, fontsize=9)
    return fig


def _overlay(
    ax: Axes, mask: BoolArray, rgb: tuple[float, float, float], alpha: float = 0.45
) -> None:
    """Tint the True pixels of `mask` with a translucent color over the image."""
    rgba = np.zeros((*mask.shape, 4))
    rgba[mask] = (*rgb, alpha)
    ax.imshow(rgba, interpolation="nearest")


def _ghost_panel_fig(images: SummaryImages, theme: Theme) -> Figure:
    """Build the mean image with region-matched ghost/signal masks for both axes.

    Draws the masks the ghost metrics averaged. For each in-plane axis it shows
    the ghost patch (where the phantom rolled half the FOV lands clear of the
    phantom) and its source on the phantom (that patch rolled back). The PE pair
    (cyan/red) feeds ghost%. The readout pair (green/amber) feeds RO%, the
    background-relative baseline whose difference from ghost% is ACRg. That way
    both reported percentages can be checked against where they are sampled. A
    zeroed image edge dropped from the statistics (magenta) is marked when
    present. If the PE axis is unknown, the analysis file has no ghost pairs and the
    panel is blank. The base image follows the theme's colormap; the region fills
    keep their own colors.
    """
    fig = Figure(figsize=(2.0, 2.0 * _PANEL_ASPECT))
    ax = fig.add_subplot(111)
    ax.imshow(
        images.signal,
        cmap=theme.panel_cmap,
        vmin=0,
        vmax=np.percentile(images.signal, 99),
        interpolation="nearest",
    )
    handles = []
    if (ghost := images.ghost) is not None:
        _overlay(ax, ghost.ro_signal, _RO_SRC_RGB)
        _overlay(ax, ghost.ro_ghost, _RO_GHOST_RGB)
        _overlay(ax, ghost.pe_signal, _GHOST_SRC_RGB)
        _overlay(ax, ghost.pe_ghost, _GHOST_RGB)
        handles += [
            Patch(color=_GHOST_SRC_RGB, label="PE signal"),
            Patch(color=_GHOST_RGB, label="PE ghost"),
            Patch(color=_RO_SRC_RGB, label="RO signal"),
            Patch(color=_RO_GHOST_RGB, label="RO ghost"),
        ]
    if images.invalid_mask.any():
        _overlay(ax, images.invalid_mask, _INVALID_RGB, alpha=0.9)
        handles.append(Patch(color=_INVALID_RGB, label="invalid edge"))
    if handles:
        # The labels sit on the image, so they need the translucent box behind
        # them even though the theme draws legends without a frame.
        ax.legend(
            handles=handles,
            fontsize=5,
            loc="lower right",
            frameon=True,
            framealpha=0.6,
            handlelength=1.0,
            borderpad=0.3,
            labelspacing=0.2,
        )
    ax.set_title("N/2 ghost", fontsize=9)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines[:].set_visible(False)
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.90)
    return fig


def signal_panel(analysis: QAAnalysis, theme: Theme = DEFAULT_THEME) -> Figure:
    """Draw the mean signal image with the phantom outline and ROI."""
    images = analysis.images
    return _panel_fig(
        images.signal,
        "signal",
        theme=theme,
        hull=images.phantom_hull,
        roi=images.roi,
    )


def sfnr_panel(analysis: QAAnalysis, theme: Theme = DEFAULT_THEME) -> Figure:
    """Draw the voxelwise SFNR image with the ROI."""
    images = analysis.images
    return _panel_fig(images.sfnr, "SFNR", theme=theme, roi=images.roi)


def fluctuation_noise_panel(
    analysis: QAAnalysis, theme: Theme = DEFAULT_THEME
) -> Figure:
    """Draw the log-scaled fluctuation-noise image with the outline and ROI."""
    images = analysis.images
    return _panel_fig(
        images.fluctuation_noise,
        "fluct noise (log)",
        theme=theme,
        hull=images.phantom_hull,
        roi=images.roi,
        log=True,
    )


def static_noise_panel(analysis: QAAnalysis, theme: Theme = DEFAULT_THEME) -> Figure:
    """Draw the odd-even static-noise image with the outline and ROI."""
    images = analysis.images
    return _panel_fig(
        images.static_noise,
        "static noise",
        theme=theme,
        hull=images.phantom_hull,
        roi=images.roi,
    )


def ghost_panel(analysis: QAAnalysis, theme: Theme = DEFAULT_THEME) -> Figure:
    """Draw the mean image with the N/2 ghost and signal sampling regions."""
    return _ghost_panel_fig(analysis.images, theme)
