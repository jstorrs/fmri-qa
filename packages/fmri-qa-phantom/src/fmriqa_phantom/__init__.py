"""Simulated FBIRN protocol scans of the FBIRN stability phantom.

`protocol` holds the two published FBIRN protocols, `simulate` renders a run of
one from the phantom's exact k-space, and `files` writes a session as NIfTI with
BIDS sidecars and a record of the settings. The `fmri-qa-phantom` command is
`cli`.
"""

from .files import expected_readings, write_session
from .protocol import PROTOCOLS, InvalidSettingError, Protocol, Run
from .simulate import Phantom, Scanner, simulate

__all__ = [
    "PROTOCOLS",
    "InvalidSettingError",
    "Phantom",
    "Protocol",
    "Run",
    "Scanner",
    "expected_readings",
    "simulate",
    "write_session",
]
