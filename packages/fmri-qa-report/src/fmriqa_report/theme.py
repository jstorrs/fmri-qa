"""The report `Theme`: the visual settings the matplotlib panels follow.

A `Theme` carries every color and the font family a run page's figures use,
except the fills of the N/2 ghost-region figure, which keep their own colors.
The plotting functions take it as an argument, and `rc_params()` exposes it as
matplotlib rcParams for what they leave to matplotlib's defaults. The default
mirrors the page stylesheet's light tokens: gray images, an accent and a second
series color, and the page's ink and rule colors on plain axes. A group rebrands
by instantiating its own.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cycler import cycler

if TYPE_CHECKING:
    from matplotlib.typing import RcKeyType


@dataclass(frozen=True, slots=True)
class Theme:
    """Colors and fonts for a rendered report's matplotlib panels."""

    panel_cmap: str = "gray"  # colormap of the image panels
    panel_accent: str = "#2a78d6"  # page `--accent`; the primary series
    panel_secondary: str = "#eb6834"  # the second series
    panel_overlay: str = "#eb6834"  # ROI box and phantom outline on images
    panel_ink: str = "#0f1417"  # page `--ink`; axis labels and text
    panel_muted: str = "#5c656b"  # page `--ink-3`; ticks, reference and zero lines
    panel_rule: str = "#c9d1d4"  # page `--rule-2`; axis edges
    panel_grid: str = "#e0e5e7"  # page `--rule`; grid lines
    panel_font_family: str | None = None  # None keeps the matplotlib default family

    def rc_params(self) -> "dict[RcKeyType, object]":
        """Build the matplotlib rcParams that style the panels to match the page.

        A driver activates these with `matplotlib.rc_context` around figure
        building, so the colormap, the two-color series cycle, the plain axes
        (no top or right spine, no legend frame) in the page's ink and rule
        colors, and the font follow the theme.
        """
        rc: dict[RcKeyType, object] = {
            "image.cmap": self.panel_cmap,
            "axes.prop_cycle": cycler(color=[self.panel_accent, self.panel_secondary]),
            "axes.edgecolor": self.panel_rule,
            "axes.labelcolor": self.panel_ink,
            "text.color": self.panel_ink,
            "xtick.color": self.panel_muted,
            "ytick.color": self.panel_muted,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "grid.color": self.panel_grid,
            "legend.frameon": False,
        }
        if self.panel_font_family is not None:
            rc["font.family"] = self.panel_font_family
        return rc


#: The theme a report uses when none is given: the page stylesheet's light
#: colors, gray images, and the default font.
DEFAULT_THEME = Theme()
