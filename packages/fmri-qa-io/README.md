# fmri-qa-io

The file formats and filesystem IO for [fmri-qa](../../README.md): reading
scans and the `.qa.nc` analysis file.

[`fmri-qa-core`](../fmri-qa-core) stays pure, with no filesystem or
native-library dependency, so it can run in the browser under Pyodide. Anything
that touches a file or an external program lives here instead.

Not on PyPI yet. Install it from GitHub, which brings `fmri-qa-core` with it:

```bash
uv pip install "fmri-qa-io @ git+https://github.com/jstorrs/fmri-qa#subdirectory=packages/fmri-qa-io"
```

```python
import fmriqa as q
import fmriqa_io

scan = fmriqa_io.load_scan("scan.nii.gz")  # NIfTI + BIDS sidecar beside it
analysis = q.analyze(scan, name="scan.nii.gz")
fmriqa_io.save_analysis(analysis, "qa.nc")  # netCDF-4
same = fmriqa_io.load_analysis("qa.nc")
```

## What it exports

- `load_scan(path)`: read a 4-D NIfTI (`.nii` or `.nii.gz`) and the `.json`
  sidecar with the same stem, and return a `fmriqa.QAScan`.
- `scan_from_bytes(nifti, sidecar)`: the same decode from bytes. It is what a
  browser page calls with the bytes of a dropped file. `fmriqa_io.decode` imports
  only the standard library, numpy, nibabel, core and the pure modules of
  `mrqa_scan_kit`, so it works under Pyodide.
- `save_analysis(analysis, path)` and `load_analysis(path)`: the analysis file as one
  netCDF-4 file, written through `netCDF4`. The analysis file's schema (compose,
  decompose, validation) is core's. This package is only the container.

Also here: `fmriqa_io.testing.write_phantom` (a synthetic phantom NIfTI and
sidecar for tests and docs).

DICOM import, NIfTI decoding, atomic file writes and the path helpers are in
[mr-qa-scan-kit](https://github.com/jstorrs/mr-qa-common/tree/main/packages/mr-qa-scan-kit),
shared with acr-mr-qa.

## Dependencies

numpy, nibabel, `mr-qa-scan-kit` and `fmri-qa-core`. `netCDF4` is native, so it is
declared with `sys_platform != 'emscripten'` and a browser install skips it.
There the analysis file container is unavailable, and `scan_from_bytes` still
works.

The package root is lazy. Importing a Pyodide-safe submodule never imports the
filesystem-bound ones.

[The analysis file](https://jstorrs.github.io/fmri-qa/user-guide/analysis-file.html) documents the `.qa.nc`
format.
