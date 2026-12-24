"""The page's entry points and the settings they read, without a browser."""

import io
import json
import zipfile
from dataclasses import asdict

import numpy as np
import pytest

from fmriqa_io import scan_from_bytes
from fmriqa_phantom import InvalidSettingError, SessionSettings
from fmriqa_phantom.page import generate
from fmriqa_phantom.session import LIMITS, PRESETS, settings_from_dict


def test_a_generated_session_is_what_it_saves() -> None:
    seen: list[float] = []
    made = generate(json.dumps({"volumes": 5, "seed": 3}), seen.append)
    summary = json.loads(made.summary_json)
    assert summary["runs"][1] == {
        "name": "fbirn_flip10",
        "volumes": 5,
        "slices": 30,
        "matrix": 64,
    }
    assert seen == sorted(seen)
    assert seen[-1] == 1.0

    archive = zipfile.ZipFile(io.BytesIO(made.archive))
    assert archive.namelist() == [
        "fbirn_flip77.nii.gz",
        "fbirn_flip77.json",
        "fbirn_flip10.nii.gz",
        "fbirn_flip10.json",
        "ground-truth.json",
    ]
    truth = json.loads(archive.read("ground-truth.json"))
    assert settings_from_dict(truth["settings"]) == SessionSettings(volumes=5, seed=3)
    assert truth["expected"] == summary["expected"]

    scan = scan_from_bytes(
        archive.read("fbirn_flip10.nii.gz"),
        archive.read("fbirn_flip10.json"),
        name="scan",
    )
    pixels = np.frombuffer(made.pixels, "<u2").reshape(2, 5, 30, 64, 64)
    # Volume 4, slice 9 of the second run: rows run from +y down.
    assert np.array_equal(pixels[1, 4, 9], scan.data[:, ::-1, 9, 4].T)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{", "must be JSON"),
        ("[]", "a JSON object"),
        ('{"ghosts": 1}', "ghosts"),
        ('{"snr": "high"}', "snr must be a number"),
        ('{"volumes": 2.5}', "volumes must be a whole number"),
        ('{"protocol": 1}', "protocol must be text"),
        ('{"protocol": "abcd"}', "protocol must be fbirn or first-birn"),
        ('{"coil": "birdcage"}', "coil must be uniform or 8-channel or"),
        ('{"field_t": 7}', "field_t must be 1.5 or 3"),
        ('{"drift_pct": 21}', "drift_pct must be from -20 to 20"),
        ('{"volumes": 4, "spikes": 5}', "at most the 4 volumes"),
    ],
)
def test_bad_settings_are_refused(text: str, message: str) -> None:
    with pytest.raises(InvalidSettingError, match=message):
        generate(text)


def test_every_number_has_limits() -> None:
    settings = asdict(SessionSettings())
    assert set(settings) == {"protocol", "field_t", "coil", *LIMITS}


def test_presets_are_valid_and_distinct() -> None:
    made = [settings_from_dict(preset.settings) for preset in PRESETS]
    assert len(set(made)) == len(PRESETS)
    assert made[0] == SessionSettings()
