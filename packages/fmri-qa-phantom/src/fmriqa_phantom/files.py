"""Write a simulated session: NIfTI, BIDS sidecars and the ground truth."""

import gzip
import json
import math
from collections.abc import Callable, Iterator
from dataclasses import asdict
from pathlib import Path

import nibabel as nib
import numpy as np
import numpy.typing as npt
from mrqa_scan_kit.rename import atomic_file, write_text_atomically
from mrqa_scan_kit.versions import installed_version

from .protocol import Protocol, Run
from .simulate import Phantom, Scanner, simulate, steady_signal

__all__ = ["GROUND_TRUTH", "expected_readings", "session_files", "write_session"]

#: The session's record of its settings and the readings to expect.
GROUND_TRUTH = "ground-truth.json"


def _stem(protocol: Protocol, index: int) -> str:
    stem = f"{protocol.name}_flip{protocol.runs[index].flip_deg:g}"
    repeats = [run.flip_deg for run in protocol.runs[:index]]
    earlier = repeats.count(protocol.runs[index].flip_deg)
    return f"{stem}_{earlier + 1}" if earlier else stem


def session_files(protocol: Protocol) -> list[str]:
    """Return the names `write_session` gives a protocol's files."""
    stems = [_stem(protocol, i) for i in range(len(protocol.runs))]
    return [f"{s}{end}" for s in stems for end in (".nii.gz", ".json")] + [GROUND_TRUTH]


def expected_readings(
    protocol: Protocol, run: Run, phantom: Phantom, scanner: Scanner
) -> dict[str, float]:
    """Return what the settings imply for one run, at the phantom's center.

    A measurement differs a little: it averages over a region that the coil
    shading makes brighter, and drops the first volumes.

    Returns
    -------
    dict of str to float
        ``signal``; ``snr``, signal over thermal noise; ``sfnr``, signal over
        thermal and instability noise together; ``instability_pct`` and
        ``drift_pct``, percent of the signal.
    """
    signal = steady_signal(protocol, run, phantom)
    snr = scanner.snr * signal / steady_signal(protocol, protocol.runs[0], phantom)
    return {
        "signal": signal,
        "snr": snr,
        "sfnr": 1 / math.hypot(1 / snr, scanner.instability_pct / 100),
        "instability_pct": scanner.instability_pct,
        "drift_pct": scanner.drift_pct,
    }


def _sidecar(
    protocol: Protocol, index: int, *, field_t: float, stem: str
) -> dict[str, object]:
    """Return the BIDS sidecar dcm2niix would write, marked as synthetic."""
    readout_s = (protocol.matrix - 1) * protocol.echo_spacing_ms / 1000
    return {
        "Modality": "MR",
        "MagneticFieldStrength": field_t,
        "Manufacturer": "Synthetic",
        "ManufacturersModelName": "fmri-qa-phantom",
        "SoftwareVersions": installed_version("fmri-qa-phantom"),
        "SeriesDescription": stem,
        "SeriesNumber": index + 1,
        "ImageComments": "Simulated FBIRN phantom scan. Not from a scanner.",
        "MRAcquisitionType": "2D",
        "ScanningSequence": "EP_GR",
        "RepetitionTime": protocol.tr_ms / 1000,
        "EchoTime": protocol.te_ms / 1000,
        "FlipAngle": protocol.runs[index].flip_deg,
        "SliceThickness": protocol.thickness_mm,
        "SpacingBetweenSlices": protocol.spacing_mm,
        "PhaseEncodingDirection": "j",
        "EffectiveEchoSpacing": protocol.echo_spacing_ms / 1000,
        "TotalReadoutTime": readout_s,
    }


def _nifti(protocol: Protocol, series: npt.NDArray[np.float32]) -> bytes:
    """Encode a run as gzipped NIfTI, stored as unscaled 16-bit integers."""
    pixel, spacing = protocol.pixel_mm, protocol.spacing_mm
    affine = np.diag([pixel, pixel, spacing, 1.0])
    affine[:2, 3] = -(protocol.matrix // 2) * pixel
    affine[2, 3] = protocol.slice_centers_mm()[0]
    stored = np.clip(np.rint(series), 0, np.iinfo(np.uint16).max).astype(np.uint16)
    image = nib.Nifti1Image(stored, affine)
    image.header.set_zooms((pixel, pixel, spacing, protocol.tr_ms / 1000))
    image.header.set_xyzt_units("mm", "sec")
    # mtime=0, so the same settings give the same bytes. The images are mostly
    # noise, which a higher level spends seconds on for a few percent.
    return gzip.compress(image.to_bytes(), compresslevel=1, mtime=0)


def write_session(
    directory: Path,
    protocol: Protocol,
    *,
    phantom: Phantom | None = None,
    scanner: Scanner | None = None,
    seed: int = 0,
    field_t: float = 3.0,
    on_written: Callable[[Path], None] | None = None,
) -> list[Path]:
    """Simulate every run of a protocol into `directory`.

    Each run becomes ``<protocol>_flip<angle>.nii.gz`` with its ``.json``
    sidecar, and `GROUND_TRUTH` records the settings and `expected_readings`.
    Files of the same name are replaced.

    Parameters
    ----------
    directory : Path
        Created if missing.
    protocol, phantom, scanner, seed
        As for `simulate`.
    field_t : float
        The field strength the sidecars record. It changes nothing else.
    on_written : callable, optional
        Called with each NIfTI path as it is written.

    Returns
    -------
    list of Path
        The NIfTI files, in the order of ``protocol.runs``.
    """
    phantom = phantom or Phantom()
    scanner = scanner or Scanner()
    directory.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for index, stem in _stems(protocol):
        series = simulate(protocol, index, phantom=phantom, scanner=scanner, seed=seed)
        path = directory / f"{stem}.nii.gz"
        with atomic_file(path) as partial:
            partial.write_bytes(_nifti(protocol, series))
        sidecar = _sidecar(protocol, index, field_t=field_t, stem=stem)
        _write_json(directory / f"{stem}.json", sidecar)
        written.append(path)
        if on_written:
            on_written(path)
    truth = {
        "protocol": asdict(protocol),
        "phantom": asdict(phantom),
        "scanner": asdict(scanner),
        "seed": seed,
        "field_t": field_t,
        "expected": {
            stem: expected_readings(protocol, protocol.runs[index], phantom, scanner)
            for index, stem in _stems(protocol)
        },
    }
    _write_json(directory / GROUND_TRUTH, truth)
    return written


def _stems(protocol: Protocol) -> Iterator[tuple[int, str]]:
    return ((i, _stem(protocol, i)) for i in range(len(protocol.runs)))


def _write_json(path: Path, value: object) -> None:
    write_text_atomically(path, json.dumps(value, indent=2) + "\n")
