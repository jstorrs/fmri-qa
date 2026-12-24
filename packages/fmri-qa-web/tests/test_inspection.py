"""`inspect_json` and `noise_json`: what the page draws of its runs."""

import base64
import json
from collections.abc import Iterator

import numpy as np
import pytest

from fmriqa.analysis import RoiBox
from fmriqa_phantom.files import SimulatedRun, simulate_session
from fmriqa_phantom.session import settings_from_dict
from fmriqa_web import bridge, series
from fmriqa_web.inspection import _box, _runs, _turned


@pytest.fixture(scope="module")
def runs() -> list[SimulatedRun]:
    settings = settings_from_dict({"volumes": 40, "ghost_pct": 5.0})
    return list(simulate_session(settings))


@pytest.fixture(scope="module")
def found(runs: list[SimulatedRun]) -> dict:
    run = runs[0]
    return json.loads(bridge.inspect_json(run.nifti, run.sidecar.encode(), "high"))


def _pixels(shown: dict) -> np.ndarray:
    pixels = shown["pixels"]
    flat = np.frombuffer(base64.b64decode(pixels["pixels"]), "<u2")
    return flat.reshape(pixels["rows"], pixels["columns"])


def _cells(region: list[list[int]]) -> Iterator[tuple[int, int]]:
    for row, column, length in region:
        yield from ((row, c) for c in range(column, column + length))


def test_an_inspection_carries_images_readings_and_curves(found: dict) -> None:
    assert found["kind"] == "inspection"
    assert found["simulated"] is True
    assert found["flip_angle"] == 77
    assert (found["volumes"], found["trimmed"]) == (38, 2)
    assert len(found["curves"]["signal"]) == 38
    assert [t["label"] for t in found["curves"]["translation"]] == ["Phase", "Readout"]
    names = {m["name"] for m in found["metrics"]}
    assert {"snr", "sfnr", "ghost_pct", "max_translation", "fwhm"} <= names
    for shown in found["maps"].values():
        assert _pixels(shown).shape == (64, 64)


def test_the_shapes_lie_where_the_image_shows_them(found: dict) -> None:
    signal, ghost = _pixels(found["maps"]["signal"]), _pixels(found["maps"]["ghost"])
    roi = found["roi"]
    inside = signal[roi["row0"] : roi["row1"] + 1, roi["col0"] : roi["col1"] + 1]
    assert inside.shape == (21, 21)
    assert inside.min() > 0.9 * inside.max()

    # Phase encoding runs down the image, so its ghost is above and below.
    ghosts = list(_cells(found["regions"]["pe_ghost"]))
    baseline = list(_cells(found["regions"]["ro_ghost"]))
    rows = [row for row, _ in ghosts]
    assert min(rows) < 10
    assert max(rows) > 53
    mean = [np.mean([ghost[c] for c in cells]) for cells in (ghosts, baseline)]
    assert mean[0] > 3 * mean[1]


def test_an_image_is_turned_with_anterior_at_the_top_and_its_shapes_with_it() -> None:
    mask = np.zeros((6, 8), bool)
    mask[1:4, 5:8] = True  # x 1 to 3, y 5 to 7
    turned = _turned(mask)
    assert turned.shape == (8, 6)
    assert turned[0:3, 1:4].all()
    assert _runs(mask) == [[0, 1, 3], [1, 1, 3], [2, 1, 3]]
    assert _box(RoiBox(1, 4, 5, 8), 8) == {"row0": 0, "row1": 2, "col0": 1, "col1": 3}


def test_an_analysis_just_made_is_not_made_again(phantom_bytes, monkeypatch) -> None:
    calls = []
    real = series.fmriqa.analyze
    monkeypatch.setattr(series, "_RECENT", type(series._RECENT)(limit=5))
    monkeypatch.setattr(
        series.fmriqa, "analyze", lambda *a, **k: (calls.append(1), real(*a, **k))[1]
    )
    bridge.analyze_json(*phantom_bytes, "p")
    first = json.loads(bridge.inspect_json(*phantom_bytes, "p"))
    assert len(calls) == 1
    assert first["simulated"] is False


def test_a_run_that_cannot_be_analyzed_says_why(short_phantom_bytes) -> None:
    found = json.loads(bridge.inspect_json(short_phantom_bytes, None, "short"))
    assert found["kind"] == "failure"
    assert "frame count 2" in found["reason"]


def test_the_noise_of_a_session_is_split(runs: list[SimulatedRun]) -> None:
    high, low = ((r.nifti, r.sidecar.encode()) for r in runs)
    found = json.loads(bridge.noise_json(*high, *low))
    assert found["kind"] == "noise"
    # SNR 450 is 0.222 percent of the signal, so 0.049 squared.
    assert found["thermal"] == pytest.approx(0.0494, rel=0.15)
    assert 0 <= found["instability"] < 0.02


def test_runs_of_different_geometry_are_refused(
    runs: list[SimulatedRun], phantom_bytes
) -> None:
    run = (runs[0].nifti, runs[0].sidecar.encode())
    found = json.loads(bridge.noise_json(*run, *phantom_bytes))
    assert found["kind"] == "refused"
    assert found["reason"]
