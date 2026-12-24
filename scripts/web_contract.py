"""Write what the browser pages are built from: the contract and the simulator's form.

The QA page is built from `web/src/generated/contract.json`, so it never restates
the dcm2niix flags or the `--json` schema version. `fmriqa_web.contract()` is the
source. It also returns the package versions, for the page to show; they are left
out of this file because they change with every release and would make it
non-deterministic.

The simulator page is built from `phantom.json` beside it: the form's defaults,
limits and presets, from `fmriqa_phantom.page.form()`.

`packages/fmri-qa-web/tests/test_contract.py` fails when a committed file drifts
from `render()` or `phantom()`.

Run from the workspace root: `uv run python scripts/web_contract.py`.
"""

import json
from pathlib import Path

from fmriqa_phantom.page import form
from fmriqa_web import contract

__all__ = ["OUTPUT", "PHANTOM", "main", "phantom", "render"]

OUTPUT = Path(__file__).resolve().parent.parent / "web/src/generated/contract.json"
PHANTOM = OUTPUT.with_name("phantom.json")


def phantom() -> str:
    """Return the simulator page's form as its file's exact text."""
    return json.dumps(form(), sort_keys=True, indent=2) + "\n"


def render() -> str:
    """Return the contract as the file's exact text: sorted keys, indent 2."""
    stable = {k: v for k, v in contract().items() if k != "versions"}
    return json.dumps(stable, sort_keys=True, indent=2) + "\n"


def main() -> None:
    """Write the files."""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render(), encoding="utf-8")
    PHANTOM.write_text(phantom(), encoding="utf-8")


if __name__ == "__main__":
    main()
