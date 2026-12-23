"""The exception contract: every promised error, and its dual catchability."""


import pytest

from fmriqa_launcher.exceptions import LauncherError, RequestError, SessionError
from fmriqa_launcher.version import launcher_version


def test_request_error_keeps_its_problems_and_renders_them_joined() -> None:
    err = RequestError(["missing PatientID", "no image files found"])
    assert err.problems == ("missing PatientID", "no image files found")
    assert str(err) == "missing PatientID; no image files found"


def test_request_error_is_a_launcher_error() -> None:
    with pytest.raises(LauncherError):
        raise RequestError(["bad series"])


def test_session_error_is_a_launcher_error() -> None:
    with pytest.raises(LauncherError):
        raise SessionError("no converter available")


def test_launcher_version_returns_a_non_empty_string() -> None:
    assert launcher_version()
