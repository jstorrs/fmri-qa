"""The packaged, freeze-safe report resources: run template and stylesheet.

The base stylesheet, the print controls and the review script come from
`mrqa_report_kit`, which acr-mr-qa's reports use too. The stylesheet here holds
only what this report adds.

Everything is read through :func:`importlib.resources.files` on this package,
never ``__file__`` arithmetic, so a zipped or frozen install resolves like an
unpacked one. These two names are the complete resource inventory. Adding a
third means teaching any future packaging step about it.
"""

from importlib.resources import files
from typing import Literal

import mrqa_report_kit as kit

__all__ = [
    "RUN_TEMPLATE",
    "STYLESHEET",
    "ResourceName",
    "read_resource",
    "read_stylesheet",
]

#: Package-relative name of a bundled resource.
type ResourceName = Literal["assets/report.css", "templates/run.html"]


#: Name of the stylesheet with the rules this report adds.
STYLESHEET: ResourceName = "assets/report.css"
#: Name of the run page template.
RUN_TEMPLATE: ResourceName = "templates/run.html"


def read_resource(name: ResourceName) -> str:
    """Return one packaged UTF-8 resource by its package-relative name."""
    return files(__package__).joinpath(name).read_text(encoding="utf-8")


def read_stylesheet() -> str:
    """Return the shared stylesheet followed by this report's own rules.

    Raises `ValueError` if the text would close the page's `<style>` element.
    """
    return kit.stylesheet(read_resource(STYLESHEET))
