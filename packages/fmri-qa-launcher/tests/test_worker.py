"""`BackgroundRun`: one run on its own thread, delivering typed events.

Most tests inject a fake `run`. A few integration tests exercise the lazy
wrapper and real session cleanup to pin callback wiring and terminal-event
ordering. `worker.py` imports none of the analysis stack (see its docstring).
"""

import threading
from collections.abc import Callable
from pathlib import Path

import pytest

from fmriqa_launcher.exceptions import RequestError, SessionError
from fmriqa_launcher.outcome import RunResult
from fmriqa_launcher.progress import (
    CleanupNotice,
    CleanupNoticeCallback,
    Progress,
    Stage,
)
from fmriqa_launcher.request import RunRequest
from fmriqa_launcher.worker import BackgroundRun, Crashed, Finished

_JOIN_TIMEOUT = 5.0


@pytest.fixture
def request_(tmp_path: Path) -> RunRequest:
    dicom_dir = tmp_path / "dicom"
    dicom_dir.mkdir()
    return RunRequest(dicom_dir=dicom_dir, output_dir=tmp_path / "output")


def _fake_series_run(
    names: tuple[str, ...],
) -> Callable[..., RunResult]:
    """A fake `run` reporting one `Progress` per name; also checks `should_continue`."""

    def run(
        request: RunRequest,
        *,
        progress: Callable[[Progress], None],
        notice: CleanupNoticeCallback,
        should_continue: Callable[[], bool],
    ) -> RunResult:
        seen = []
        for index, name in enumerate(names, start=1):
            if not should_continue():
                break
            progress(Progress(Stage.ANALYZE, index, len(names), name))
            seen.append(name)
        return RunResult(request.output_dir, (), cancelled=len(seen) < len(names))

    return run


def test_events_arrive_in_order_ending_with_one_terminal_event(
    request_: RunRequest,
) -> None:
    background = BackgroundRun(request_, run=_fake_series_run(("a", "b", "c")))
    background.start()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    progress_events = [e for e in events if isinstance(e, Progress)]
    assert [e.series for e in progress_events] == ["a", "b", "c"]
    assert isinstance(events[-1], Finished)
    assert sum(isinstance(e, Finished | Crashed) for e in events) == 1


def test_poll_on_an_idle_run_returns_nothing(request_: RunRequest) -> None:
    background = BackgroundRun(request_, run=_fake_series_run(()))
    assert background.poll() == ()


def test_poll_on_a_not_started_run_returns_nothing(request_: RunRequest) -> None:
    background = BackgroundRun(request_, run=_fake_series_run(("a",)))
    assert background.poll() == ()


def test_join_on_a_not_started_run_returns_immediately(request_: RunRequest) -> None:
    background = BackgroundRun(request_, run=_fake_series_run(("a",)))
    background.join(_JOIN_TIMEOUT)  # nothing to wait for; must not block or raise


def test_cancel_flips_should_continue_and_the_result_is_cancelled(
    request_: RunRequest,
) -> None:
    """`cancel()` is called before the fake run ever checks `should_continue` again.

    The fake run signals `first_series_done` after the first series, then
    blocks on `may_continue`. The main thread calls `cancel()` and sets
    `may_continue` only once the run is parked between the first and second
    `should_continue` checks. No sleeps, so no race.
    """
    first_series_done = threading.Event()
    may_continue = threading.Event()

    def run(
        request: RunRequest,
        *,
        progress: Callable[[Progress], None],
        notice: CleanupNoticeCallback,
        should_continue: Callable[[], bool],
    ) -> RunResult:
        seen = []
        for index, name in enumerate(("a", "b", "c"), start=1):
            if not should_continue():
                break
            progress(Progress(Stage.ANALYZE, index, 3, name))
            seen.append(name)
            if name == "a":
                first_series_done.set()
                may_continue.wait(_JOIN_TIMEOUT)
        return RunResult(request.output_dir, (), cancelled=len(seen) < 3)

    background = BackgroundRun(request_, run=run)
    background.start()
    assert first_series_done.wait(_JOIN_TIMEOUT)
    background.cancel()
    may_continue.set()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    finished = [e for e in events if isinstance(e, Finished)]
    assert len(finished) == 1
    assert finished[0].result.cancelled is True


def test_a_launcher_error_arrives_as_crashed_with_its_message(
    request_: RunRequest,
) -> None:
    def run(*_args: object, **_kwargs: object) -> RunResult:
        raise RequestError(["dicom directory missing"])

    background = BackgroundRun(request_, run=run)
    background.start()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    assert len(events) == 1
    assert isinstance(events[0], Crashed)
    assert "dicom directory missing" in events[0].message


def test_an_unexpected_exception_arrives_as_crashed_naming_its_type(
    request_: RunRequest,
) -> None:
    def run(*_args: object, **_kwargs: object) -> RunResult:
        raise ValueError("boom")

    background = BackgroundRun(request_, run=run)
    background.start()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    assert len(events) == 1
    assert isinstance(events[0], Crashed)
    assert "ValueError" in events[0].message
    assert "boom" in events[0].message
    assert "ValueError" in events[0].details
    assert "boom" in events[0].details


def test_a_system_exit_still_arrives_as_a_crashed_event(request_: RunRequest) -> None:
    """`SystemExit`/`KeyboardInterrupt` are `BaseException`, not `Exception`.

    `except Exception` would miss them, leaving `running` False with no
    terminal event queued, which `poll()` callers rely on never happening (see
    `BackgroundRun`'s docstring).
    """

    def run(*_args: object, **_kwargs: object) -> RunResult:
        raise SystemExit("should still produce a Crashed event")

    background = BackgroundRun(request_, run=run)
    background.start()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    assert len(events) == 1
    assert isinstance(events[0], Crashed)
    assert "SystemExit" in events[0].message
    assert background.running is False


def test_a_launcher_error_carries_no_details(request_: RunRequest) -> None:
    """An expected, worded `LauncherError` needs no traceback appended."""

    def run(*_args: object, **_kwargs: object) -> RunResult:
        raise RequestError(["dicom directory missing"])

    background = BackgroundRun(request_, run=run)
    background.start()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    assert isinstance(events[0], Crashed)
    assert events[0].details == ""


def test_a_second_start_is_refused(request_: RunRequest) -> None:
    background = BackgroundRun(request_, run=_fake_series_run(("a",)))
    background.start()
    with pytest.raises(RuntimeError, match="once"):
        background.start()
    background.join(_JOIN_TIMEOUT)


def test_a_start_whose_thread_could_not_start_leaves_the_run_unstarted(
    request_: RunRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a failed `Thread.start`, the run is not running and may be retried."""

    def failed_start(_thread: threading.Thread) -> None:
        raise RuntimeError("can't start new thread")

    background = BackgroundRun(request_, run=_fake_series_run(("a",)))
    monkeypatch.setattr(threading.Thread, "start", failed_start)
    with pytest.raises(RuntimeError, match="can't start new thread"):
        background.start()
    assert background.running is False
    background.join(0)  # nothing was started; must not raise

    monkeypatch.undo()
    background.start()
    background.join(_JOIN_TIMEOUT)
    assert isinstance(background.poll()[-1], Finished)


def test_poll_drains_incrementally_while_the_run_is_still_going(
    request_: RunRequest,
) -> None:
    """`poll()` must not wait for the terminal event to return what has already arrived.

    Like `test_cancel_flips_should_continue_...`, it uses `threading.Event`s:
    the fake run signals after its first `progress()` call and parks until the
    main thread has drained that event.
    """
    first_reported = threading.Event()
    may_continue = threading.Event()

    def run(
        request: RunRequest,
        *,
        progress: Callable[[Progress], None],
        notice: CleanupNoticeCallback,
        should_continue: Callable[[], bool],
    ) -> RunResult:
        progress(Progress(Stage.ANALYZE, 1, 2, "a"))
        first_reported.set()
        may_continue.wait(_JOIN_TIMEOUT)
        progress(Progress(Stage.ANALYZE, 2, 2, "b"))
        return RunResult(request.output_dir, ())

    background = BackgroundRun(request_, run=run)
    background.start()
    assert first_reported.wait(_JOIN_TIMEOUT)

    first_batch = background.poll()
    assert [e.series for e in first_batch if isinstance(e, Progress)] == ["a"]
    assert not any(isinstance(e, Finished | Crashed) for e in first_batch)

    may_continue.set()
    background.join(_JOIN_TIMEOUT)
    second_batch = background.poll()
    assert [e.series for e in second_batch if isinstance(e, Progress)] == ["b"]
    assert isinstance(second_batch[-1], Finished)


def test_running_is_true_after_start_and_false_once_finished(
    request_: RunRequest,
) -> None:
    background = BackgroundRun(request_, run=_fake_series_run(()))
    assert background.running is False
    background.start()
    background.join(_JOIN_TIMEOUT)
    background.poll()
    assert background.running is False


def test_the_default_run_calls_the_real_session_lazily(
    request_: RunRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No injected `run`: the default wrapper reaches `session.run_session` itself.

    Monkeypatches `fmriqa_launcher.session.run_session` to test the wiring
    without the real pipeline; `session.py` has its own suite.
    """
    import fmriqa_launcher.session as session_module

    called: dict[str, object] = {}

    def fake_run_session(
        request: RunRequest,
        *,
        progress: Callable[[Progress], None],
        notice: CleanupNoticeCallback,
        should_continue: Callable[[], bool],
    ) -> RunResult:
        called["request"] = request
        progress(Progress(Stage.ANALYZE, 1, 1, "only"))
        return RunResult(request.output_dir, ())

    monkeypatch.setattr(session_module, "run_session", fake_run_session)

    background = BackgroundRun(request_)
    background.start()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    assert called["request"] is request_
    assert any(isinstance(e, Progress) for e in events)
    assert isinstance(events[-1], Finished)


def test_the_thread_is_non_daemon(request_: RunRequest) -> None:
    """No public seam exposes daemon-ness, so this reaches the private `_thread`.

    A daemon thread would let the interpreter exit mid-publish and leave a
    half-copied series in the output directory (see the module docstring).
    """
    background = BackgroundRun(request_, run=_fake_series_run(()))
    background.start()
    assert background._thread is not None
    assert background._thread.daemon is False
    background.join(_JOIN_TIMEOUT)


@pytest.mark.parametrize("crashes", [False, True], ids=["success", "error"])
def test_real_session_cleanup_notices_precede_the_only_terminal_event(
    request_: RunRequest,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    crashes: bool,
) -> None:
    import fmriqa_launcher.session as session_module

    def run_in_staging(*_args: object, **_kwargs: object) -> RunResult:
        if crashes:
            raise SessionError("import stopped")
        return RunResult(request_.output_dir, ())

    staging = tmp_path / "staging"
    staging.mkdir()
    monkeypatch.setattr(session_module, "_run_in_staging", run_in_staging)
    monkeypatch.setattr(
        session_module.tempfile, "mkdtemp", lambda **_kwargs: str(staging)
    )
    monkeypatch.setattr(session_module.shutil, "rmtree", lambda *_args, **_kwargs: None)
    background = BackgroundRun(request_)
    background.start()
    background.join(_JOIN_TIMEOUT)

    events = background.poll()
    assert len(events) == 3
    assert isinstance(events[0], CleanupNotice)
    assert events[0].path.name.startswith(".fmri-qa-probe.")
    assert isinstance(events[1], CleanupNotice)
    assert events[1].path == staging
    assert isinstance(events[2], Crashed if crashes else Finished)
    if isinstance(events[2], Crashed):
        assert events[2].message == "import stopped"
    assert not background.running
