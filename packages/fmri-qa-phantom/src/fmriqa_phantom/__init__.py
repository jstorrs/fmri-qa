"""Simulated FBIRN protocol scans of the FBIRN stability phantom.

`protocol` holds the two published FBIRN protocols, `simulate` renders a run of
one from the phantom's exact k-space, `session` gathers what a user may choose,
and `files` turns a session into NIfTI with BIDS sidecars and a record of the
settings. The `fmri-qa-phantom` command is `cli`, and `page` serves the browser
page.
"""

from mrqa_phantom_kit.settings import InvalidSettingError

from .files import SimulatedRun, expected_readings, simulate_session, write_session
from .protocol import PROTOCOLS, Protocol, Run
from .session import SessionSettings
from .simulate import Phantom, Scanner, simulate

__all__ = [
    "PROTOCOLS",
    "InvalidSettingError",
    "Phantom",
    "Protocol",
    "Run",
    "Scanner",
    "SessionSettings",
    "SimulatedRun",
    "expected_readings",
    "simulate",
    "simulate_session",
    "write_session",
]
