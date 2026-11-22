"""`Panel`, driven against a fake background run with no pipeline or sleeps.

Tests are gated on whether a real `tk.Tk()` root can be built (see the `root`
fixture), not on `$DISPLAY`, which is unset on Windows and macOS even when a
display exists. `_FakeBackground` has the shape of `worker.BackgroundRun`
(`start`/`poll`/`cancel`/`running`) with no thread. A test pushes events onto
it and calls `panel._tick()` itself, so tests are fast and deterministic.
"""

from __future__ import annotations

import contextlib
import gc
import tkinter as tk
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from fmriqa_launcher import panel as panel_module
from fmriqa_launcher.outcome import Published, Refused, RunResult
from fmriqa_launcher.panel import Panel
from fmriqa_launcher.progress import CleanupNotice, Progress, Stage
from fmriqa_launcher.request import FormValues, RunRequest
from fmriqa_launcher.results import Opener
from fmriqa_launcher.worker import Crashed, Event, Finished


def _recording_opener(sink: list[str]) -> Opener:
    """An `Opener` that records what it was asked to open and reports success."""

    def opener(uri: str) -> bool:
        sink.append(uri)
        return True

    return opener


@pytest.fixture
def root() -> Iterator[tk.Tk]:
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("no display available to build a tk.Tk root")
    try:
        yield window
    finally:
        with contextlib.suppress(tk.TclError):  # a test may already have destroyed it
            window.destroy()
        # The callback retains Panel and its Tk variables after destroy().
        # Release those cycles on this thread, before worker tests can collect
        # them and run Variable.__del__ outside Tk's owning thread.
        window.report_callback_exception = tk.Tk.report_callback_exception.__get__(
            window
        )
        gc.collect()


class _FakeBackground:
    """A `worker.BackgroundRun`-shaped stand-in: no thread, no real pipeline.

    A test calls `push()` and then `Panel._tick()` directly. `start()` only
    records the call and `poll()` synchronously drains what `push()` queued.
    """

    def __init__(self, request: RunRequest) -> None:
        self.request = request
        self.start_called = False
        self.cancel_called = False
        self._events: list[Event] = []
        self._running = False

    def start(self) -> None:
        self.start_called = True
        self._running = True

    def poll(self) -> tuple[Event, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def cancel(self) -> None:
        self.cancel_called = True

    @property
    def running(self) -> bool:
        return self._running

    def push(self, event: Event) -> None:
        self._events.append(event)
        if isinstance(event, Finished | Crashed):
            self._running = False


class _Factory:
    """Records every `_FakeBackground` a `Panel` creates, in creation order."""

    def __init__(self) -> None:
        self.made: list[_FakeBackground] = []

    def __call__(self, request: RunRequest) -> _FakeBackground:
        fake = _FakeBackground(request)
        self.made.append(fake)
        return fake

    @property
    def last(self) -> _FakeBackground:
        return self.made[-1]


def _valid_form(tmp_path: Path, *, open_report: bool = True) -> FormValues:
    dicom_dir = tmp_path / "dicom"
    dicom_dir.mkdir()
    return FormValues(
        dicom_dir=str(dicom_dir),
        output_dir=str(tmp_path / "output"),
        open_report=open_report,
    )


def _set_form(panel: Panel, values: FormValues) -> None:
    panel._dicom_var.set(values.dicom_dir)
    panel._output_var.set(values.output_dir)
    panel._open_var.set(values.open_report)
    panel._advanced_vars["trim_sec"].set(values.trim_sec)
    panel._advanced_vars["detrend"].set(values.detrend)
    panel._advanced_vars["center"].set(values.center)
    panel._advanced_vars["roi_size"].set(values.roi_size)


def _published(name: str, output_dir: Path) -> Published:
    return Published(
        name=name,
        directory=output_dir / name,
        scan=output_dir / name / f"{name}.nii.gz",
        sidecar=None,
        analysis=output_dir / name / f"{name}.qa.nc",
        report=output_dir / name / f"{name}.html",
    )


def test_a_fresh_panel_reads_back_the_default_form_values(root: tk.Tk) -> None:
    panel = Panel(root)
    assert panel.form_values() == FormValues(open_report=True)


def test_a_successful_run_fills_the_bar_and_opens_the_report(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        panel_module.messagebox, "showerror", lambda *a, **_k: errors.append(a)
    )
    opened: list[str] = []
    factory = _Factory()
    panel = Panel(root, background=factory, opener=_recording_opener(opened))

    _set_form(panel, _valid_form(tmp_path, open_report=True))
    panel._on_run()
    assert factory.last.start_called is True

    output_dir = Path(factory.last.request.output_dir)
    result = RunResult(output_dir, (_published("scan", output_dir),))
    factory.last.push(Finished(result))
    panel._tick()

    assert panel._status_var.get() == "1 of 1 series published"
    assert panel._progress["value"] == panel._progress["maximum"]
    assert not panel._run_button.instate(["disabled"])
    assert not panel._open_button.instate(["disabled"])
    assert opened == [output_dir.joinpath("scan", "scan.html").as_uri()]
    assert panel.exit_code == 0
    assert errors == []


def test_a_second_run_bounces_the_bar_over_the_same_range_as_the_first(
    root: tk.Tk, tmp_path: Path
) -> None:
    factory = _Factory()
    panel = Panel(root, background=factory, opener=_recording_opener([]))
    _set_form(panel, _valid_form(tmp_path, open_report=False))

    panel._on_run()
    first_maximum = panel._progress["maximum"]
    output_dir = Path(factory.last.request.output_dir)
    result = RunResult(output_dir, (_published("scan", output_dir),))
    factory.last.push(Finished(result))
    panel._tick()
    assert panel._progress["maximum"] != first_maximum  # the run left its ticks

    panel._on_run()

    assert str(panel._progress["mode"]) == "indeterminate"
    assert panel._progress["maximum"] == first_maximum


def test_an_all_refused_run_reports_a_plain_headline(
    root: tk.Tk, tmp_path: Path
) -> None:
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path, open_report=False))
    panel._on_run()

    output_dir = Path(factory.last.request.output_dir)
    result = RunResult(
        output_dir, (Refused(name="scan", existing=output_dir / "scan"),)
    )
    factory.last.push(Finished(result))
    panel._tick()

    assert (
        panel._status_var.get()
        == "All 1 series already have results in the output folder"
    )
    assert panel._open_button.instate(["disabled"])


def test_a_crash_is_reported_on_the_status_line_and_the_log(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *a, **k: None)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()

    factory.last.push(Crashed("no converter is available", "Traceback: boom"))
    panel._tick()

    assert "no converter is available" in panel._status_var.get()
    log = panel._log_widget.get("1.0", "end")
    assert "no converter is available" in log
    assert "Traceback: boom" in log
    assert not panel._run_button.instate(["disabled"])
    assert panel.exit_code == 1


def test_an_invalid_form_shows_one_dialog_listing_every_problem_and_starts_nothing(
    root: tk.Tk, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        panel_module.messagebox,
        "showerror",
        lambda *a, **_k: shown.append(a),
    )
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, FormValues(dicom_dir="", output_dir="", trim_sec="not-a-number"))

    panel._on_run()

    assert len(shown) == 1
    message = str(shown[0][1])
    assert "DICOM directory" in message
    assert "Output directory" in message
    assert "Trim" in message
    assert factory.made == []


def test_closing_mid_run_cancels_and_the_stopping_message_persists(
    root: tk.Tk, tmp_path: Path
) -> None:
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()

    panel._on_close()
    assert factory.last.cancel_called is True
    stopping = panel._status_var.get()
    assert "Stopping" in stopping

    factory.last.push(Progress(Stage.ANALYZE, 1, 2, "scan"))
    panel._tick()
    assert panel._status_var.get() == stopping  # not overwritten by ordinary progress

    assert root.winfo_exists()  # not destroyed yet -- the run has not finished


def test_closing_mid_run_destroys_once_finished_with_no_auto_open(
    root: tk.Tk, tmp_path: Path
) -> None:
    opened: list[str] = []
    factory = _Factory()
    panel = Panel(root, background=factory, opener=_recording_opener(opened))
    _set_form(panel, _valid_form(tmp_path, open_report=True))
    panel._on_run()

    panel._on_close()
    output_dir = Path(factory.last.request.output_dir)
    result = RunResult(output_dir, (_published("scan", output_dir),))
    factory.last.push(Finished(result))
    panel._tick()

    assert opened == []
    with pytest.raises(tk.TclError):
        root.winfo_exists()


def test_closing_mid_run_destroys_once_crashed_with_no_dialog(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        panel_module.messagebox, "showerror", lambda *a, **_k: errors.append(a)
    )
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()

    panel._on_close()
    factory.last.push(Crashed("no converter is available", "Traceback: boom"))
    panel._tick()

    assert errors == []
    with pytest.raises(tk.TclError):
        root.winfo_exists()


def test_a_second_close_destroys_immediately(root: tk.Tk, tmp_path: Path) -> None:
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()

    panel._on_close()  # first close: asks the run to stop
    panel._on_close()  # second close: destroys regardless of the run's state

    with pytest.raises(tk.TclError):
        root.winfo_exists()


def _callback_error(panel: Panel, message: str = "a callback blew up") -> None:
    try:
        raise RuntimeError(message)
    except RuntimeError as exc:
        panel._on_callback_exception(RuntimeError, exc, exc.__traceback__)


def _mainloop_until(root: tk.Tk, done: Callable[[], bool]) -> None:
    """Exercise real callback supervision; a missing recovery cannot hang the suite."""
    timed_out = False

    def timeout() -> None:
        nonlocal timed_out
        timed_out = True
        root.quit()

    def check() -> None:
        if done():
            root.quit()
        else:
            root.after(1, check)

    timeout_id = root.after(5000, timeout)
    root.after(0, check)
    try:
        root.mainloop()
    finally:
        with contextlib.suppress(tk.TclError):
            root.after_cancel(timeout_id)
    assert not timed_out, "callback recovery did not complete"
    assert done()


@pytest.mark.parametrize("crashes", [False, True], ids=["finished", "crashed"])
def test_callback_failure_retains_worker_until_terminal_and_preserves_error(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, crashes: bool
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *a, **k: None)
    factory = _Factory()
    opened: list[str] = []
    panel = Panel(root, background=factory, opener=_recording_opener(opened))
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()
    assert panel._run_button.instate(["disabled"])

    _callback_error(panel)

    assert factory.last.cancel_called is True
    assert factory.last.running
    assert panel._run_button.instate(["disabled"])
    assert "a callback blew up" in panel._status_var.get()
    assert "a callback blew up" in panel._log_widget.get("1.0", "end")
    status = panel._status_var.get()
    panel._on_run()
    assert len(factory.made) == 1
    panel._recovery_tick()
    assert panel._background is factory.last
    assert panel._run_button.instate(["disabled"])

    leftover = tmp_path / "leftover"
    output_dir = factory.last.request.output_dir
    factory.last.push(Progress(Stage.REPORT, 1, 1, "scan"))
    factory.last.push(CleanupNotice(leftover, "can be deleted"))
    factory.last.push(
        Crashed("worker crashed")
        if crashes
        else Finished(RunResult(output_dir, (_published("scan", output_dir),)))
    )
    panel._recovery_tick()

    assert panel._background is None
    assert not panel._run_button.instate(["disabled"])
    assert panel._status_var.get() == status
    assert panel.exit_code == 1
    assert str(leftover) in panel._log_widget.get("1.0", "end")
    assert opened == []
    assert panel._open_button.instate(["disabled"])
    panel._on_run()
    assert len(factory.made) == 2


def test_failure_mid_batch_preserves_cleanup_notice_and_terminal(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    monkeypatch.setattr(panel_module, "_TICK_MS", 1)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()

    def broken_bar(_state: panel_module.BarState) -> None:
        raise RuntimeError("bar rendering failed")

    monkeypatch.setattr(panel, "_apply_bar_state", broken_bar)
    leftover = tmp_path / "leftover"
    factory.last.push(Progress(Stage.ANALYZE, 1, 1, "scan"))
    factory.last.push(CleanupNotice(leftover, "remove manually"))
    factory.last.push(Crashed("worker ended"))
    # Both the progress callback and Tk's exception backstop hit the broken
    # renderer. The real mainloop must survive and run recovery itself.
    _mainloop_until(root, lambda: panel._background is None)

    assert panel._background is None
    assert str(leftover) in panel._log_widget.get("1.0", "end")
    assert "bar rendering failed" in panel._status_var.get()
    assert not panel._run_button.instate(["disabled"])
    assert panel.exit_code == 1


def test_superseded_poll_callbacks_cannot_poll_or_schedule_for_a_later_run(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    callbacks: list[Callable[[], None]] = []
    after = root.after

    def record_after(delay: int, callback: Callable[[], None]) -> str:
        callbacks.append(callback)
        return after(delay, callback)

    monkeypatch.setattr(root, "after", record_after)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()
    normal = callbacks[-1]
    _callback_error(panel)
    recovery = callbacks[-1]
    count = len(callbacks)
    normal()
    assert len(callbacks) == count

    factory.last.push(Crashed("ended"))
    recovery()
    panel._on_run()
    factory.last.push(Progress(Stage.ANALYZE, 1, 1, "next scan"))
    count = len(callbacks)
    normal()
    recovery()
    assert len(callbacks) == count
    assert panel._status_var.get() == "Starting..."
    callbacks[-1]()
    assert "next scan" in panel._status_var.get()


@pytest.mark.parametrize("second_close", [False, True])
def test_close_during_recovery_waits_until_terminal_unless_closed_twice(
    root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    second_close: bool,
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()
    _callback_error(panel)
    status = panel._status_var.get()
    panel._on_close()
    assert root.winfo_exists()
    assert panel._status_var.get() == status
    assert factory.last.cancel_called
    if second_close:
        panel._on_close()
        assert factory.last.running
    else:
        factory.last.push(Crashed("ended"))
        panel._recovery_tick()
    with pytest.raises(tk.TclError):
        root.winfo_exists()
    assert panel.exit_code == 1


def test_recovery_keeps_closing_after_repeated_log_rendering_errors(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module, "_TICK_MS", 1)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()
    panel._on_close()

    attempts: list[str] = []

    def broken_log(line: str) -> None:
        attempts.append(line)
        raise RuntimeError("log rendering failed")

    monkeypatch.setattr(panel, "_append_log", broken_log)
    factory.last.push(Progress(Stage.ANALYZE, 1, 1, "scan"))
    factory.last.push(CleanupNotice(tmp_path / "leftover", "remove manually"))
    factory.last.push(Crashed("ended"))
    _mainloop_until(root, lambda: panel._background is None)
    assert any(
        "Internal error: RuntimeError: log rendering failed" in s for s in attempts
    )
    assert any("remove manually" in s for s in attempts)
    with pytest.raises(tk.TclError):
        root.winfo_exists()
    assert panel.exit_code == 1


def test_callback_error_without_worker_returns_to_idle(
    root: tk.Tk, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    panel = Panel(root)
    _callback_error(panel)
    assert panel._background is None
    assert not panel._run_button.instate(["disabled"])
    assert panel.exit_code == 1
    assert "a callback blew up" in panel._status_var.get()


def test_a_callback_error_after_recovery_is_reported_like_the_first(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    panel._on_run()
    _callback_error(panel, "first")

    _callback_error(panel, "during recovery")
    assert "first" in panel._status_var.get()
    assert "during recovery" not in panel._status_var.get()

    factory.last.push(Crashed("worker crashed"))
    panel._recovery_tick()
    assert panel._background is None

    _callback_error(panel, "second")
    assert "second" in panel._status_var.get()
    assert "second" in panel._log_widget.get("1.0", "end")


def test_consecutive_idle_callback_errors_are_each_reported(
    root: tk.Tk, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    panel = Panel(root)
    _callback_error(panel, "first")
    _callback_error(panel, "second")
    assert "second" in panel._status_var.get()
    assert "second" in panel._log_widget.get("1.0", "end")


def test_idle_error_finalization_cannot_escape_the_callback_backstop(
    root: tk.Tk, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    panel = Panel(root)
    attempted = False

    def broken_inputs(_enabled: bool) -> None:
        nonlocal attempted
        attempted = True
        raise RuntimeError("input rendering failed")

    def failed_callback() -> None:
        raise ValueError("original error")

    monkeypatch.setattr(panel, "_set_inputs_enabled", broken_inputs)
    root.after(0, failed_callback)
    _mainloop_until(root, lambda: attempted)
    assert panel._status_var.get() == "Internal error: ValueError: original error"
    assert panel.exit_code == 1


def test_callback_error_after_window_destruction_does_not_raise(root: tk.Tk) -> None:
    panel = Panel(root)
    root.destroy()
    _callback_error(panel)
    assert panel.exit_code == 1


def test_failed_worker_start_does_not_wait_for_a_terminal_event(
    root: tk.Tk, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)

    def failed_start(background: _FakeBackground) -> None:
        # Like BackgroundRun when Thread.start raises: the run is left
        # unstarted, so it is not running and no terminal event will arrive.
        raise RuntimeError("could not start thread")

    monkeypatch.setattr(_FakeBackground, "start", failed_start)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path))
    with pytest.raises(RuntimeError, match="could not start thread") as raised:
        panel._on_run()
    panel._on_callback_exception(RuntimeError, raised.value, None)
    panel._recovery_tick()
    assert panel._background is None
    assert not panel._run_button.instate(["disabled"])
    assert "could not start thread" in panel._status_var.get()
    assert panel.exit_code == 1


def test_a_failed_open_when_done_is_logged_and_keeps_the_headline_and_exit_code(
    root: tk.Tk, tmp_path: Path
) -> None:
    factory = _Factory()
    panel = Panel(root, background=factory, opener=lambda _uri: False)
    _set_form(panel, _valid_form(tmp_path, open_report=True))
    panel._on_run()
    output_dir = Path(factory.last.request.output_dir)
    result = RunResult(output_dir, (_published("scan", output_dir),))
    factory.last.push(Finished(result))
    panel._tick()

    assert panel._status_var.get() == "1 of 1 series published"
    assert "Could not open results: no browser could be started" in (
        panel._log_widget.get("1.0", "end")
    )
    assert panel.exit_code == 0
    assert not panel._open_button.instate(["disabled"])


def test_the_open_button_reports_an_opener_raising_oserror_without_dying(
    root: tk.Tk, tmp_path: Path
) -> None:
    def _raising_opener(_uri: str) -> bool:
        raise FileNotFoundError("no such browser")

    factory = _Factory()
    panel = Panel(root, background=factory, opener=_raising_opener)
    _set_form(panel, _valid_form(tmp_path, open_report=False))
    panel._on_run()
    output_dir = Path(factory.last.request.output_dir)
    result = RunResult(output_dir, (_published("scan", output_dir),))
    factory.last.push(Finished(result))
    panel._tick()

    panel._on_open()

    assert "Could not open results" in panel._status_var.get()
    assert panel.exit_code == 0


def test_the_open_button_reports_a_failed_open_without_dying(
    root: tk.Tk, tmp_path: Path
) -> None:
    factory = _Factory()
    panel = Panel(root, background=factory, opener=lambda _uri: False)
    _set_form(panel, _valid_form(tmp_path, open_report=False))
    panel._on_run()
    output_dir = Path(factory.last.request.output_dir)
    result = RunResult(output_dir, (_published("scan", output_dir),))
    factory.last.push(Finished(result))
    panel._tick()

    panel._on_open()  # must not raise

    assert "Could not open results" in panel._status_var.get()
    assert "no browser could be started" in panel._log_widget.get("1.0", "end")


@pytest.mark.parametrize("crashes", [False, True], ids=["success", "error"])
def test_cleanup_notices_append_to_log_and_allow_following_events(
    root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    crashes: bool,
) -> None:
    monkeypatch.setattr(panel_module.messagebox, "showerror", lambda *_a, **_k: None)
    factory = _Factory()
    panel = Panel(root, background=factory)
    _set_form(panel, _valid_form(tmp_path, open_report=False))
    panel._on_run()
    progress = Progress(Stage.ANALYZE, 1, 2, "scan")
    factory.last.push(progress)
    panel._tick()
    status = panel._status_var.get()
    bar = panel._progress["value"]
    leftover = tmp_path / "leftover"
    factory.last.push(CleanupNotice(leftover, "can be deleted"))
    panel._tick()

    assert panel._status_var.get() == status
    assert panel._progress["value"] == bar
    assert panel._last_progress is progress
    assert panel._run_button.instate(["disabled"])
    assert f"WARNING: {leftover}: can be deleted" in panel._log_widget.get("1.0", "end")

    output_dir = factory.last.request.output_dir
    factory.last.push(Progress(Stage.REPORT, 1, 2, "scan"))
    factory.last.push(CleanupNotice(leftover, "still present"))
    factory.last.push(
        Crashed("import stopped")
        if crashes
        else Finished(RunResult(output_dir, (_published("scan", output_dir),)))
    )
    panel._tick()
    assert not panel._run_button.instate(["disabled"])
    assert panel.exit_code == (1 if crashes else 0)
    log = panel._log_widget.get("1.0", "end")
    assert "Rendering report" in log
    assert "still present" in log
    assert (
        "import stopped" if crashes else "1 of 1 series published"
    ) in panel._status_var.get()
