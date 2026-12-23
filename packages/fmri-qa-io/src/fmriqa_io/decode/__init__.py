"""Decode a scan from bytes: NIfTI and BIDS sidecar in, `QAScan` out.

`scan_from_bytes` takes bytes, so it runs where there is no filesystem, such as
a browser page under Pyodide handed the bytes of a dropped file.
`fmriqa_io.load_scan` reads the files and calls it.

Import rule: this subpackage imports only the standard library (no filesystem
or subprocess use), numpy, nibabel, `fmriqa` and the pure modules of
`mrqa_scan_kit`. It never imports netCDF4, dcm2niix or another `fmriqa_io`
submodule, so it stays installable and importable under Pyodide.
`tests/test_decode_isolation.py` checks this.
"""

from .scan import scan_from_bytes

__all__ = [
    "scan_from_bytes",
]
