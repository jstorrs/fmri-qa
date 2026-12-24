"""`fmri-qa-phantom`: simulate an FBIRN session of the FBIRN phantom."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from mrqa_phantom_kit.coil import HEAD_COILS
from mrqa_phantom_kit.settings import InvalidSettingError
from mrqa_scan_kit.versions import installed_version

from .files import session_names, write_session
from .protocol import PROTOCOLS
from .session import FIELD_STRENGTHS_T, SessionSettings

__all__ = ["main"]

#: Each numeric option, the setting it gives, and its help.
_NUMBERS = (
    ("--volumes", "volumes", "volumes per run"),
    ("--diameter", "diameter_mm", "phantom diameter in mm"),
    ("--t1", "t1_ms", "T1 of the gel in ms"),
    ("--t2star", "t2star_ms", "T2* of the gel in ms"),
    ("--snr", "snr", "signal over thermal noise in the first run"),
    (
        "--instability",
        "instability_pct",
        "volume-to-volume gain fluctuation, percent of signal (std)",
    ),
    ("--drift", "drift_pct", "signal drift over a run, percent"),
    ("--ghost", "ghost_pct", "N/2 ghost, percent of signal"),
    (
        "--coil-correction",
        "coil_correction_pct",
        "how much of the coil's shading the scanner corrects, percent",
    ),
    ("--shift", "shift_mm", "movement along the phase-encode axis over a run, mm"),
    (
        "--spikes",
        "spikes",
        "volumes hit by an RF spike in the middle slice, per run",
    ),
    ("--seed", "seed", "random seed"),
)


def _parser() -> argparse.ArgumentParser:
    defaults = SessionSettings()
    parser = argparse.ArgumentParser(
        prog="fmri-qa-phantom",
        description="Simulate an FBIRN protocol session of the FBIRN phantom, "
        "as NIfTI with BIDS sidecars.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    version = installed_version("fmri-qa-phantom")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version}")
    parser.add_argument("directory", type=Path, help="where to write the session")
    parser.add_argument(
        "--protocol",
        choices=sorted(PROTOCOLS),
        default=defaults.protocol,
        help="fbirn: 30 slices, a 77 and 10 degree pair (2007 on). "
        "first-birn: 27 slices, one 90 degree run (2003-2006)",
    )
    parser.add_argument(
        "--field",
        dest="field_t",
        type=float,
        choices=FIELD_STRENGTHS_T,
        default=defaults.field_t,
        help="field strength in tesla; first-birn uses TE 40 ms at 1.5",
    )
    parser.add_argument(
        "--coil",
        choices=HEAD_COILS,
        default=defaults.coil,
        help="receive coil; more channels are brighter near the edge",
    )
    for option, name, text in _NUMBERS:
        default = getattr(defaults, name)
        parser.add_argument(
            option,
            dest=name,
            metavar=option.removeprefix("--").upper(),
            type=type(default),
            default=default,
            help=text,
        )
    parser.add_argument(
        "--force", action="store_true", help="replace files already in the directory"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Simulate a session; return the exit status."""
    chosen = vars(_parser().parse_args(argv))
    directory: Path = chosen.pop("directory")
    force: bool = chosen.pop("force")
    try:
        settings = SessionSettings(**chosen)
        existing = [n for n in session_names(settings) if (directory / n).exists()]
        if existing and not force:
            print(
                f"ERROR: {directory} already holds {', '.join(existing)}; "
                "use --force to replace",
                file=sys.stderr,
            )
            return 1
        for path in write_session(directory, settings):
            print(path, flush=True)
    except (InvalidSettingError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0
