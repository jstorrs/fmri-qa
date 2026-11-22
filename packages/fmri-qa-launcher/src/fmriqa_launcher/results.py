"""Where to look at a finished run: one report, or the folder of them.

A leaf module that needs only `RunResult`'s shape, so the panel can offer an
"open results" button without importing `argparse`, `fmriqa` or
`fmriqa_report`.
"""

import webbrowser
from collections.abc import Callable

from .outcome import RunResult

__all__ = ["Opener", "open_results"]

# Injectable so a test never launches a real browser.
#: Callable that opens a URL and reports whether it succeeded; ``webbrowser.open`` in
#: production. `open_results` treats a False return, or an ``OSError``, as failure.
Opener = Callable[[str], bool]


def open_results(result: RunResult, *, opener: Opener = webbrowser.open) -> bool:
    """Open `result`'s output with `opener`; return whether it succeeded.

    One published series opens its report. More than one opens
    `result.output_dir`, so a browser can list the series folders. If nothing
    was published, nothing opens and it returns True: there was nothing to
    open, so nothing failed. It returns False when `opener` reports that it
    could not open the URI or raises `OSError`.
    """
    published = result.published
    if not published:
        return True
    target = published[0].report if len(published) == 1 else result.output_dir
    try:
        return opener(target.as_uri())
    except OSError:
        # webbrowser's Unix launchers let Popen's OSError escape
        return False
