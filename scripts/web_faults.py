"""Draw `web/src/faults.webp`, the pictures on the page's simulation tiles.

One tile for each preset of `fmriqa_phantom.session`, in order, three to a row:
the slice of the 77° run that the analysis measures, in the window that shows
the fault best. A fault that no single image shows is drawn as its time course,
its noise over time, or the difference between the run's start and end.

Run from the workspace root after changing a preset:
`uv run python scripts/web_faults.py`.
"""

import json
from pathlib import Path
from typing import Literal

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageDraw

from fmriqa_phantom.files import ground_truth, simulate_session
from fmriqa_phantom.session import PRESETS, settings_from_dict

__all__ = ["OUTPUT", "main"]

OUTPUT = Path(__file__).resolve().parent.parent / "web/src/faults.webp"
COLUMNS, TILE = 3, 192
#: Display windows, as fractions of the signal at the center.
_FULL, _PHANTOM, _BACKGROUND = (0.0, 1.25), (0.9, 1.15), (0.0, 0.08)
#: How each preset is drawn: a display window, or one of the pictures below.
_VIEWS: dict[str, tuple[float, float] | Literal["course", "difference", "noise"]] = {
    "healthy": _FULL,
    "noise": _PHANTOM,
    "instability": "course",
    "drift": "course",
    "array": (0.0, 3.6),
    "array-corrected": "noise",
    "ghosting": _BACKGROUND,
    "shift": "difference",
    "spikes": _PHANTOM,
}
#: The time course's height, in percent of the mean signal.
_COURSE_RANGE = 4.0
#: Half the width of the central region the time course averages, in voxels.
_HALF_WIDTH = 10


def _grey(pixels: npt.NDArray[np.float64], low: float, high: float) -> Image.Image:
    grey = np.clip((pixels - low) / (high - low), 0, 1) * 255
    image = Image.fromarray(grey.astype(np.uint8))
    return image.resize((TILE, TILE), Image.Resampling.LANCZOS)


def _course(signal: npt.NDArray[np.float64]) -> Image.Image:
    """Draw the signal over time, in percent of its mean."""
    size = TILE * 4  # drawn large and reduced, for smooth lines
    percent = 100 * (signal / signal.mean() - 1)
    x = np.linspace(0.08, 0.92, len(signal)) * size
    y = (0.5 - percent / _COURSE_RANGE) * size
    image = Image.new("L", (size, size))
    draw = ImageDraw.Draw(image)
    draw.line([(x[0], size / 2), (x[-1], size / 2)], fill=80, width=4)
    draw.line(list(zip(x.tolist(), y.tolist(), strict=True)), fill=230, width=8)
    return image.resize((TILE, TILE), Image.Resampling.LANCZOS)


def _tile(key: str, changed: dict[str, object]) -> Image.Image:
    settings = settings_from_dict(changed)
    run = next(iter(simulate_session(settings)))
    images = run.images[:, :, run.images.shape[2] // 2, 2:].astype(np.float64)
    # (x, y, t) to (t, row, column), with +y, anterior, at the top.
    volumes = images.transpose(2, 1, 0)[:, ::-1]
    center = volumes.shape[1] // 2
    middle = slice(center - _HALF_WIDTH, center + _HALF_WIDTH)
    course = volumes[:, middle, middle].mean(axis=(1, 2))
    signal = float(course.mean())
    match _VIEWS[key]:
        case "course":
            return _course(course)
        case "difference":
            change = volumes[-10:].mean(axis=0) - volumes[:10].mean(axis=0)
            return _grey(change, -signal, signal)
        case "noise":
            noise = volumes.std(axis=0)
            return _grey(noise, 0, 1.25 * float(noise[middle, middle].mean()))
        case (low, high):
            spikes = json.loads(ground_truth(settings))["spiked_volumes"][run.stem]
            # Numbered from 1, and the first two volumes are dropped above.
            shown = volumes[spikes[0] - 3] if spikes else volumes[0]
            return _grey(shown, low * signal, high * signal)


def main() -> None:
    """Write the sheet."""
    rows = -(-len(PRESETS) // COLUMNS)
    sheet = Image.new("L", (COLUMNS * TILE, rows * TILE))
    for i, preset in enumerate(PRESETS):
        tile = _tile(preset.key, dict(preset.settings))
        sheet.paste(tile, (i % COLUMNS * TILE, i // COLUMNS * TILE))
    sheet.save(OUTPUT, quality=80, method=6)


if __name__ == "__main__":
    main()
