r"""Move a `QAAnalysis` to and from a single `.qa.nc` file.

The on-disk form is one netCDF-4 file. Every array is a variable under its
dotted path (`curves.weisskoff.cv`, `images.ghost.pe_ghost`) over named, shared
dimensions. Everything else (settings, provenance, scalar measurements, labels)
is a JSON document in the global attribute `document`, and every scalar
measurement is also an attribute of its own, so a number can be read without
decoding JSON. The file opens in MATLAB with no toolbox, in R through `ncdf4`, at
a shell through `ncdump`, and in Python through netCDF4-python or xarray, and one
image can be read without loading the rest. `netcdf` holds the layout and the
reasoning behind it.

The document and arrays themselves are the schema, and that stays in
`fmriqa.analysis.serialize` (`decompose`, `compose`), pure and
usable without a filesystem. This package is only the container they travel in.

`ls` this package to find a concern:

* `netcdf` -- the netCDF-4 file: dimensions, variables, attributes and the
              units a reader is told
"""

import json
from pathlib import Path

from mrqa_scan_kit.rename import atomic_file

from fmriqa.analysis.serialize.compose import compose
from fmriqa.analysis.serialize.decompose import decompose
from fmriqa.analysis.validation import validate_analysis, validate_document
from fmriqa.analysis.values import QAAnalysis
from fmriqa.exceptions import InvalidAnalysisFileError

from . import netcdf

__all__ = ["load_analysis", "save_analysis"]

# How a malformed analysis file or document fails in decompose, compose, validate or
# encode: a missing key, a field of the wrong shape or type, a closed-set string
# from outside its set, an int too large for its container. One set serves both
# directions, because a member added to one side alone would let the other
# raise past its guard, and `load_analysis` promises only `InvalidAnalysisFileError`.
_MALFORMED = (
    AttributeError,
    IndexError,
    KeyError,
    OverflowError,
    TypeError,
    ValueError,
)


def save_analysis(analysis: QAAnalysis, path: str | Path) -> Path:
    """Write `analysis` to `path` as a netCDF-4 file and return the path.

    Missing parent directories are created. The file name is used as given,
    including a name with no suffix.

    The write is atomic: the file goes to a temporary beside the destination and
    is moved into place only once it is whole. A truncated netCDF file looks
    complete until it is opened, and the archive is read months later by
    something that never saw the run, so an interrupted write must leave the
    destination untouched.

    The analysis file is checked against the reader's contract before anything is
    written, so a write that succeeds is one `load_analysis` will accept.
    Otherwise a bad value (a malformed sidecar field, say) would survive saving,
    fail only when a report opens the file, and replace any valid analysis file
    already at `path`. The whole file is laid out before anything is opened, so
    an analysis file the container cannot hold is refused just as early.

    Raises
    ------
    InvalidAnalysisFileError
        If the analysis file would not read back. Nothing is written, and an existing
        file at `path` is left as it was.
    """
    out = Path(path)
    try:
        document, arrays = decompose(analysis)
        validate_analysis(analysis)
        # Round-trip through JSON once, because that is what the reader will
        # see. The in-memory document still holds numpy scalars where the file
        # will hold plain numbers, and the type check is written against the
        # file. The file publishes this parsed form, as its document text and
        # as attributes.
        stored = json.loads(json.dumps(document))
        validate_document(stored)
        content = netcdf.encode(stored, arrays)
    except _MALFORMED as exc:
        raise InvalidAnalysisFileError(
            out, f"refusing to write an analysis file that would not read back: {exc}"
        ) from exc
    out.parent.mkdir(parents=True, exist_ok=True)
    with atomic_file(out) as temporary:
        netcdf.write(content, temporary)
    return out


def load_analysis(path: str | Path) -> QAAnalysis:
    """Read a `QAAnalysis` back from a file written by `save_analysis`.

    Only a file at this build's `ANALYSIS_SCHEMA_VERSION` is read.

    Raises
    ------
    InvalidAnalysisFileError
        If the file is not a readable analysis file, is malformed, or carries a
        `schema_version` this build does not read.
    """
    src = Path(path)
    try:
        # Decided by the leading bytes, not the suffix: `--analysis-file` writes
        # the name the user asked for, so a suffix is only a convention.
        with src.open("rb") as fh:
            magic = fh.read(len(netcdf.MAGIC))
        if magic != netcdf.MAGIC:
            raise InvalidAnalysisFileError(src, "not an fmri-qa analysis file")
        text, arrays = netcdf.read(src)
        document = json.loads(text)
        if not isinstance(document, dict):
            raise InvalidAnalysisFileError(
                src, "malformed analysis file: expected a JSON object"
            )
    except InvalidAnalysisFileError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        # The container reader answers a file it cannot read with its own
        # `InvalidAnalysisFileError`. What is left here is the file never opening
        # (`OSError`: missing, a directory, unreadable) and the JSON failing to
        # parse.
        raise InvalidAnalysisFileError(src, str(exc)) from exc

    try:
        validate_document(document)
        analysis = compose(document, arrays)
        validate_analysis(analysis)
        return analysis
    except InvalidAnalysisFileError:
        raise
    except _MALFORMED as exc:
        raise InvalidAnalysisFileError(src, f"malformed analysis file: {exc}") from exc
