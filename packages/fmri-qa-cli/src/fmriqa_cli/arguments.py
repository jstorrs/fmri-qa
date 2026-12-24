"""Argument types the commands share, and their `--version`.

The `argparse` `type=` callables that reject an out-of-range value at parse
time, so a bad flag is a usage error with a clear message and not a traceback
deep in the pipeline.
"""

import argparse
import math

import fmriqa as q


class PrintVersion(argparse.Action):
    """`--version`, resolved on use rather than when the parser is built."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: object,
        option_string: str | None = None,
    ) -> None:
        """Print the program name and core version, then exit."""
        # Print to stdout, then exit. `parser.exit(message=...)` would send it
        # to stderr, where argparse's own `action="version"` never puts it.
        print(f"{parser.prog} {q.core_version()}")
        parser.exit()


def nonnegative_float(value: str) -> float:
    """Parse a finite number of at least zero."""
    parsed = float(value)
    if not math.isfinite(parsed) or parsed < 0:
        raise argparse.ArgumentTypeError(
            "expected a finite number greater than or equal to 0"
        )
    return parsed


def positive_int(value: str) -> int:
    """Parse a positive integer."""
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return parsed


def nonempty(value: str) -> str:
    """Accept a non-empty path argument."""
    if not value:
        raise argparse.ArgumentTypeError("expected a non-empty path")
    return value


def nonnegative_int(value: str) -> int:
    """Parse an integer of at least zero."""
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError(
            "expected an integer greater than or equal to 0"
        )
    return parsed
