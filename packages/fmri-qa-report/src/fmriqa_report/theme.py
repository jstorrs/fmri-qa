"""The report `Theme`: the visual settings the matplotlib panels follow.

It is mr-qa-report-kit's, shared with acr-mr-qa. The plotting functions take it
as an argument, and `rc_params()` exposes it as matplotlib rcParams for what they
leave to matplotlib's defaults. It covers every color of a run page's figures
except the fills of the N/2 ghost-region figure, which keep their own.
"""

from mrqa_report_kit import Theme

__all__ = ["DEFAULT_THEME", "Theme"]

#: The theme a report uses when none is given: the page stylesheet's light
#: colors, gray images, and the default font.
DEFAULT_THEME = Theme()
