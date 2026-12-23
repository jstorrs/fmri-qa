"""Exception hierarchy for fmriqa.

`MrQaError` is the error contract: catch it to catch anything the package
raises, including future subclasses. It comes from `mrqa_scan_kit`, with the
errors acr-mr-qa raises too. Each subclass also inherits the natural stdlib type
(`ValueError`) so code that already catches that keeps working (see
style/exceptions.md).
"""

from pathlib import Path

from mrqa_scan_kit.exceptions import InvalidChoiceError, InvalidScanError, MrQaError

__all__ = [
    "IncompatibleScansError",
    "InvalidAnalysisFileError",
    "InvalidChoiceError",
    "InvalidScanError",
    "MrQaError",
]


class IncompatibleScansError(MrQaError, ValueError):
    """A high/low flip-angle scan pair cannot be combined.

    Raised when the two scans differ in geometry or acquisition settings, or
    when their phantom cores do not overlap. Also a `ValueError`. The mismatched
    ``field`` and the two values are retained for programmatic handling.
    """

    def __init__(
        self,
        field: str,
        high_value: object,
        low_value: object,
        reason: str | None = None,
    ) -> None:
        detail = f"incompatible {field}: high={high_value!r}, low={low_value!r}"
        if reason:
            detail += f"; {reason}"
        super().__init__(detail)
        self.field = field
        self.high_value = high_value
        self.low_value = low_value
        self.reason = reason


class InvalidAnalysisFileError(MrQaError, ValueError):
    """An analysis file on disk cannot be read back, or would not be.

    Raised by `fmriqa_io.load_analysis` for a file that is not an analysis file
    archive, is malformed, or was written under a schema version this build does
    not understand; and by `fmriqa_io.save_analysis` for an analysis file that fails
    the same contract, before anything is written. Also a `ValueError`, the
    natural stdlib type for unusable input. `path` is the file that failed (or
    would have been written) and `reason` states what was wrong.
    """

    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"cannot read analysis file {path}: {reason}")
        self.path = path
        self.reason = reason
