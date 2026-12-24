"""`fmri-qa-phantom`: simulate an FBIRN session of the FBIRN phantom."""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from mrqa_scan_kit.versions import installed_version

from .files import session_files, write_session
from .protocol import FIRST_BIRN_TE_1P5T_MS, PROTOCOLS, InvalidSettingError, Protocol
from .simulate import Phantom, Scanner

__all__ = ["main"]


def _parser() -> argparse.ArgumentParser:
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
        default="fbirn",
        help="fbirn: 30 slices, a 77 and 10 degree pair (2007 on). "
        "first-birn: 27 slices, one 90 degree run (2003-2006)",
    )
    parser.add_argument(
        "--field",
        type=float,
        choices=(1.5, 3.0),
        default=3.0,
        help="field strength in tesla; first-birn uses TE 40 ms at 1.5",
    )
    parser.add_argument("--volumes", type=int, default=200, help="volumes per run")
    phantom, scanner = Phantom(), Scanner()
    parser.add_argument(
        "--diameter",
        type=float,
        default=phantom.diameter_mm,
        help="phantom diameter in mm",
    )
    parser.add_argument(
        "--snr",
        type=float,
        default=scanner.snr,
        help="signal over thermal noise in the first run",
    )
    parser.add_argument(
        "--instability",
        type=float,
        default=scanner.instability_pct,
        help="volume-to-volume gain fluctuation, percent of signal (std)",
    )
    parser.add_argument(
        "--drift",
        type=float,
        default=scanner.drift_pct,
        help="signal drift over a run, percent",
    )
    parser.add_argument(
        "--ghost",
        type=float,
        default=scanner.ghost_pct,
        help="N/2 ghost, percent of signal",
    )
    parser.add_argument(
        "--shading",
        type=float,
        default=scanner.shading_pct,
        help="extra coil sensitivity at the phantom's edge, percent",
    )
    parser.add_argument(
        "--shift",
        type=float,
        default=scanner.shift_mm,
        help="movement along the phase-encode axis over a run, mm",
    )
    parser.add_argument(
        "--spikes",
        type=int,
        default=scanner.spikes,
        help="volumes hit by an RF spike in the middle slice, per run",
    )
    parser.add_argument("--seed", type=int, default=0, help="random seed")
    parser.add_argument(
        "--force", action="store_true", help="replace files already in the directory"
    )
    return parser


def _protocol(name: str, field_t: float, volumes: int) -> Protocol:
    chosen = PROTOCOLS[name]
    runs = tuple(replace(run, volumes=volumes) for run in chosen.runs)
    te_ms = chosen.te_ms
    if name == "first-birn" and field_t < 3.0:
        te_ms = FIRST_BIRN_TE_1P5T_MS
    return replace(chosen, runs=runs, te_ms=te_ms)


def main(argv: Sequence[str] | None = None) -> int:
    """Simulate a session; return the exit status."""
    args = _parser().parse_args(argv)
    try:
        protocol = _protocol(args.protocol, args.field, args.volumes)
        existing = [
            name for name in session_files(protocol) if (args.directory / name).exists()
        ]
        if existing and not args.force:
            print(
                f"ERROR: {args.directory} already holds {', '.join(existing)}; "
                "use --force to replace",
                file=sys.stderr,
            )
            return 1
        write_session(
            args.directory,
            protocol,
            phantom=Phantom(diameter_mm=args.diameter),
            scanner=Scanner(
                snr=args.snr,
                instability_pct=args.instability,
                drift_pct=args.drift,
                ghost_pct=args.ghost,
                shading_pct=args.shading,
                shift_mm=args.shift,
                spikes=args.spikes,
            ),
            seed=args.seed,
            field_t=args.field,
            on_written=lambda path: print(path, flush=True),
        )
    except (InvalidSettingError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0
