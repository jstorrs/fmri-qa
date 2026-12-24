"""A simulated session as files: NIfTI, BIDS sidecars and the ground truth."""

import gzip
import json
import math
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

import nibabel as nib
import numpy as np
import numpy.typing as npt
from mrqa_phantom_kit.files import stored
from mrqa_scan_kit.marks import burn_in
from mrqa_scan_kit.rename import atomic_file
from mrqa_scan_kit.versions import installed_version

from .protocol import Protocol, Run
from .session import SessionSettings
from .simulate import Phantom, Scanner, simulate, spiked_volumes, steady_signal

__all__ = [
    "GENERATOR",
    "GROUND_TRUTH",
    "SimulatedRun",
    "expected_readings",
    "ground_truth",
    "session_names",
    "simulate_session",
    "write_session",
]

#: What `GROUND_TRUTH` and the sidecars say made the scans.
GENERATOR = "fmri-qa-phantom"
#: The session's record of its settings and the readings to expect.
GROUND_TRUTH = "ground-truth.json"


@dataclass(frozen=True, slots=True, eq=False)
class SimulatedRun:
    """One simulated run, as an array and as its files."""

    stem: str
    images: npt.NDArray[np.uint16]  # (x, y, z, t), as the NIfTI stores them
    nifti: bytes  # gzipped
    sidecar: str  # JSON

    def files(self) -> dict[str, bytes]:
        """Return the run's files by name."""
        return {
            f"{self.stem}.nii.gz": self.nifti,
            f"{self.stem}.json": self.sidecar.encode(),
        }


def _stem(protocol: Protocol, run: Run) -> str:
    return f"{protocol.name}_flip{run.flip_deg:g}"


def session_names(settings: SessionSettings) -> list[str]:
    """Return the names of a session's files."""
    protocol = settings.acquisition()
    stems = [_stem(protocol, run) for run in protocol.runs]
    return [f"{s}{end}" for s in stems for end in (".nii.gz", ".json")] + [GROUND_TRUTH]


def expected_readings(
    protocol: Protocol, run: Run, phantom: Phantom, scanner: Scanner
) -> dict[str, float]:
    """Return what the settings imply for one run, at the phantom's center.

    A measurement differs a little: it averages over a region, and drops the
    first volumes. An array coil's SNR rises away from the center, so its
    measured SNR and SFNR are up to about 15% higher.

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


def _sidecar(protocol: Protocol, index: int, field_t: float) -> dict[str, object]:
    """Return the BIDS sidecar dcm2niix would write, marked as synthetic."""
    run = protocol.runs[index]
    return {
        "Modality": "MR",
        "MagneticFieldStrength": field_t,
        "Manufacturer": "Synthetic",
        "ManufacturersModelName": GENERATOR,
        "SoftwareVersions": installed_version("fmri-qa-phantom"),
        "SeriesDescription": _stem(protocol, run),
        "SeriesNumber": index + 1,
        "ImageComments": "Simulated FBIRN phantom scan. Not from a scanner.",
        "MRAcquisitionType": "2D",
        "ScanningSequence": "EP_GR",
        "RepetitionTime": protocol.tr_ms / 1000,
        "EchoTime": protocol.te_ms / 1000,
        "FlipAngle": run.flip_deg,
        "SliceThickness": protocol.thickness_mm,
        "SpacingBetweenSlices": protocol.spacing_mm,
        "PhaseEncodingDirection": "j",
        "EffectiveEchoSpacing": protocol.echo_spacing_ms / 1000,
        "TotalReadoutTime": (protocol.matrix - 1) * protocol.echo_spacing_ms / 1000,
    }


def _nifti(protocol: Protocol, images: npt.NDArray[np.uint16]) -> bytes:
    """Encode a run as gzipped NIfTI."""
    pixel, spacing = protocol.pixel_mm, protocol.spacing_mm
    affine = np.diag([pixel, pixel, spacing, 1.0])
    affine[:2, 3] = -(protocol.matrix // 2) * pixel
    affine[2, 3] = protocol.slice_centers_mm()[0]
    image = nib.Nifti1Image(images, affine)
    image.header.set_zooms((pixel, pixel, spacing, protocol.tr_ms / 1000))
    image.header.set_xyzt_units("mm", "sec")
    # mtime=0, so the same settings give the same bytes. The images are mostly
    # noise, which a higher level spends seconds on for a few percent.
    return gzip.compress(image.to_bytes(), compresslevel=1, mtime=0)


def _json(value: object) -> str:
    return json.dumps(value, indent=2) + "\n"


def ground_truth(settings: SessionSettings) -> str:
    """Return the text of `GROUND_TRUTH`.

    It holds the settings, `expected_readings` of each run, and which volumes
    have a spike, numbered from 1.
    """
    protocol = settings.acquisition()
    phantom, scanner = settings.phantom(), settings.scanner()
    return _json(
        {
            "generator": GENERATOR,
            "settings": asdict(settings),
            "expected": {
                _stem(protocol, run): expected_readings(protocol, run, phantom, scanner)
                for run in protocol.runs
            },
            "spiked_volumes": {
                _stem(protocol, run): [
                    v + 1
                    for v in spiked_volumes(
                        run.volumes,
                        settings.spikes,
                        run_index=index,
                        seed=settings.seed,
                    )
                ]
                for index, run in enumerate(protocol.runs)
            },
        }
    )


def simulate_session(
    settings: SessionSettings, *, on_progress: Callable[[float], object] | None = None
) -> Iterator[SimulatedRun]:
    """Simulate each run of a session in turn.

    Every image has the mark of `mrqa_scan_kit.marks` burned in, so that it
    cannot pass for a scan. There is no setting to leave it out.

    `on_progress` is called with the fraction of the session's volumes done.
    """
    protocol = settings.acquisition()
    total = len(protocol.runs)
    for index, run in enumerate(protocol.runs):

        def on_volume(
            done: int, index: int = index, volumes: int = run.volumes
        ) -> None:
            if on_progress:
                on_progress((index + done / volumes) / total)

        series = simulate(
            protocol,
            index,
            phantom=settings.phantom(),
            scanner=settings.scanner(),
            seed=settings.seed,
            on_volume=on_volume,
        )
        images = stored(series)
        # As displayed: (volume, slice, row, column), with +y, anterior, at the top.
        burn_in(images.transpose(3, 2, 1, 0)[:, :, ::-1, :])
        yield SimulatedRun(
            stem=_stem(protocol, run),
            images=images,
            nifti=_nifti(protocol, images),
            sidecar=_json(_sidecar(protocol, index, settings.field_t)),
        )


def write_session(directory: Path, settings: SessionSettings) -> Iterator[Path]:
    """Simulate a session into `directory`, yielding each NIfTI once written.

    Each run becomes ``<protocol>_flip<angle>.nii.gz`` with its ``.json``
    sidecar, and `GROUND_TRUTH` is written last. Files of the same name are
    replaced, and `directory` is created if missing.
    """
    directory.mkdir(parents=True, exist_ok=True)
    for run in simulate_session(settings):
        for name, content in run.files().items():
            _write(directory / name, content)
        yield directory / f"{run.stem}.nii.gz"
    _write(directory / GROUND_TRUTH, ground_truth(settings).encode())


def _write(path: Path, content: bytes) -> None:
    with atomic_file(path) as partial:
        partial.write_bytes(content)
