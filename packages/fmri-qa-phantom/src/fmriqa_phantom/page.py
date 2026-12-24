"""The browser page's entry points: JSON text in, JSON text and bytes out.

`web/src/phantom.worker.ts` calls `generate` under Pyodide. Nothing here holds
state or touches a file.
"""

import io
import json
import zipfile
from collections.abc import Callable
from dataclasses import asdict, dataclass

from .files import GROUND_TRUTH, ground_truth, simulate_session
from .protocol import InvalidSettingError
from .session import LIMITS, PRESETS, SessionSettings, settings_from_dict

__all__ = ["GeneratedSession", "form", "generate"]


@dataclass(frozen=True, slots=True, eq=False)
class GeneratedSession:
    """A session as the page shows and saves it."""

    summary_json: str  # `runs`, and the ground truth's readings and spikes
    pixels: bytes  # little-endian uint16, by run, volume, slice, row, column
    archive: bytes  # the ZIP to download


def form() -> dict[str, object]:
    """Return what the page's form is built from: defaults, limits and presets.

    `scripts/web_contract.py` writes it to `web/src/generated/phantom.json`, so
    the form works before Python has started and never restates a limit.
    """
    return {
        "defaults": asdict(SessionSettings()),
        "limits": LIMITS,
        "presets": [asdict(preset) for preset in PRESETS],
    }


def _zip(files: dict[str, bytes]) -> bytes:
    """Return a ZIP of `files`, the same bytes for the same files."""
    buffer = io.BytesIO()
    # Stored: the images are compressed already.
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for name, content in files.items():
            archive.writestr(zipfile.ZipInfo(name), content)
    return buffer.getvalue()


def generate(
    settings_json: str, on_progress: Callable[[float], object] | None = None
) -> GeneratedSession:
    """Simulate a session from its settings.

    `on_progress` is called with the fraction done, about once a percent.

    Raises
    ------
    InvalidSettingError
        For text that is not a JSON object, or settings that are not valid.
    """
    try:
        raw = json.loads(settings_json)
    except json.JSONDecodeError as error:
        raise InvalidSettingError("settings", settings_json, "JSON") from error
    if not isinstance(raw, dict):
        raise InvalidSettingError("settings", raw, "a JSON object")
    settings = settings_from_dict(raw)

    reported = 0.0

    def report(fraction: float) -> None:
        nonlocal reported
        if on_progress and fraction - reported >= 0.01:
            reported = fraction
            on_progress(fraction)

    files: dict[str, bytes] = {}
    pixels: list[bytes] = []
    runs: list[dict[str, object]] = []
    for run in simulate_session(settings, on_progress=report):
        files |= run.files()
        # (x, y, z, t) to (t, z, row, column), with +y, anterior, at the top.
        shown = run.images.transpose(3, 2, 1, 0)[:, :, ::-1, :]
        pixels.append(shown.astype("<u2").tobytes())
        volumes, slices, matrix, _ = shown.shape
        runs.append(
            {"name": run.stem, "volumes": volumes, "slices": slices, "matrix": matrix}
        )
    text = ground_truth(settings)
    files[GROUND_TRUTH] = text.encode()
    truth = json.loads(text)
    summary = {
        "runs": runs,
        "expected": truth["expected"],
        "spiked_volumes": truth["spiked_volumes"],
    }
    return GeneratedSession(
        summary_json=json.dumps(summary), pixels=b"".join(pixels), archive=_zip(files)
    )
