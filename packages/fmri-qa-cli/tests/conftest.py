"""Shared fixtures for the command-line tests.

`write_scan` writes the synthetic phantom to disk, `analysis` runs the pipeline
over it once per session, `bare_analysis` does the same without sidecar
metadata, and `fake_dcm2niix` builds the stub converter the import tests drive.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from mrqa_scan_kit.testing import fake_dcm2niix_script

import fmriqa as q
from fmriqa.testing import phantom_scan
from fmriqa_io.testing import write_phantom

WriteScan = Callable[..., str]
FakeDcm2niix = Callable[..., Path]


@pytest.fixture
def write_scan() -> WriteScan:
    """Return a writer of a synthetic phantom NIfTI + sidecar; it returns the path.

    The path is a `str`, as the commands take it on a command line.
    """

    def write(directory: Path, name: str = "scan", **kwargs: float) -> str:
        return str(write_phantom(directory, name, **kwargs))

    return write


@pytest.fixture(scope="session")
def analysis() -> q.QAAnalysis:
    """An analysis from the synthetic phantom, at a small ROI."""
    return q.analyze(
        phantom_scan(),
        q.AnalysisSettings(roi_size=9),
        name="scan.nii.gz",
        source="scan.nii.gz",
    )


@pytest.fixture(scope="session")
def bare_analysis() -> q.QAAnalysis:
    """An analysis with no sidecar metadata, to exercise the missing-field paths."""
    scan = q.QAScan(data=phantom_scan(seed=7).data, tr=2.0, pe_axis=1)
    return q.analyze(scan, q.AnalysisSettings(roi_size=9), name="bare.nii.gz")


@pytest.fixture
def fake_dcm2niix(tmp_path: Path) -> FakeDcm2niix:
    """Return a builder of a stub dcm2niix in `tmp_path`; see `fake_dcm2niix_script`."""

    def build(outputs, returncode=0, name="dcm2niix", **kwargs) -> Path:
        return fake_dcm2niix_script(tmp_path, outputs, returncode, name, **kwargs)

    return build
