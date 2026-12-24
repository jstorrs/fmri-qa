"""`fmri-qa-import`: convert a DICOM directory into QA-ready NIfTI.

The command is `mrqa_scan_kit.convert.command`, which acr-mr-qa runs too. It is
separate from `fmri-qa`, like `fmri-qa-hilo`, because `fmri-qa` takes scan paths
as positional arguments and a subcommand parser would change every existing
invocation.
"""

from collections.abc import Sequence

from mrqa_scan_kit.convert import command

import fmriqa as q


def import_main(argv: Sequence[str] | None = None) -> int:
    """Run `fmri-qa-import`; return the process exit status."""
    return command.import_main(argv, program="fmri-qa", version=q.core_version())
