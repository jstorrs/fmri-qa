"""The committed notices name what web/package.json pins; needs no vendor or npm.

`test_notices.py` in the web package re-renders the whole file, but needs both.
This catches a pin bumped without regenerating the notices.
"""

from pathlib import Path

from mrqa_web_build.notices import check_pins
from mrqa_web_build.project import read_project


def test_every_npm_dependency_is_named_at_its_pinned_version() -> None:
    check_pins(read_project(Path(__file__).resolve().parents[2]))
