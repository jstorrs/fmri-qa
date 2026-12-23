"""The `fmri-qa-report` command line: a saved analysis in, one HTML page out."""

from pathlib import Path

import numpy as np
import pytest

import fmriqa as q
import fmriqa_io
from fmriqa_cli import report
from fmriqa_report import render_run_page


@pytest.fixture
def saved(tmp_path, analysis) -> str:
    """The shared analysis written to disk, as the CLI would receive it."""
    return str(fmriqa_io.save_analysis(analysis, tmp_path / "scan.qa.nc"))


def test_main_reports_a_write_failure_without_a_traceback(
    tmp_path, saved, capsys
) -> None:
    blocked = tmp_path / "blocked"
    blocked.write_text("not a directory")  # a file where a parent dir must go
    rc = report.report_main([saved, "--html", str(blocked / "qa.html")])
    captured = capsys.readouterr()
    assert rc == 1
    assert "ERROR: could not write HTML" in captured.err
    assert "Traceback" not in captured.err
    # the atomic write's temporary file is an implementation detail
    assert ".tmp" not in captured.err


def test_main_creates_the_html_destination_directory(tmp_path, saved) -> None:
    """A missing output directory is created, as `--analysis-file` already does."""
    html = tmp_path / "reports" / "2026-01" / "qa.html"
    assert report.report_main([saved, "--html", str(html)]) == 0
    assert html.is_file()


def test_main_writes_a_single_file_html_report(tmp_path, saved, capsys) -> None:
    """The end-to-end render: a saved analysis in, one self-contained page out."""
    html = tmp_path / "qa.html"
    rc = report.report_main([saved, "--html", str(html)])
    captured = capsys.readouterr()
    assert rc == 0
    assert "# wrote" in captured.out
    text = html.read_text(encoding="utf-8")
    assert "data:image/svg+xml;base64," in text
    assert "<style" in text
    assert "<link" not in text
    assert text.count("<script") == 1  # the inspector review


def test_html_refuses_more_than_one_analysis(tmp_path, saved, capsys) -> None:
    html = tmp_path / "qa.html"
    with pytest.raises(SystemExit) as info:
        report.report_main([saved, saved, "--html", str(html)])
    assert info.value.code == 2
    err = capsys.readouterr().err
    assert "--html renders one analysis file into one page" in err
    assert not html.exists()


def test_html_refuses_to_overwrite_an_input(
    tmp_path, saved, capsys, monkeypatch
) -> None:
    """`--html` naming an input must fail before the analysis is read or replaced.

    The analysis is loaded first and the HTML is moved into place last, so
    without the guard the run would replace the archive with a report. The
    relative spelling is the one a shell produces.
    """
    archive = Path(saved)
    before = archive.read_bytes()
    monkeypatch.chdir(tmp_path)
    rc = report.report_main([saved, "--html", f"./{archive.name}"])
    assert rc == 1
    assert "would overwrite the input" in capsys.readouterr().err
    assert archive.read_bytes() == before


def test_main_fails_when_the_analysis_cannot_be_read(tmp_path, capsys) -> None:
    html = tmp_path / "qa.html"
    rc = report.report_main([str(tmp_path / "missing.nc"), "--html", str(html)])
    captured = capsys.readouterr()
    assert rc == 1
    assert "ERROR" in captured.err
    assert not html.exists()


def test_main_titles_a_section_from_the_analysis_provenance(tmp_path, analysis) -> None:
    """The recorded scan name is the section title, whatever the file is called."""
    path = fmriqa_io.save_analysis(analysis, tmp_path / "unrelated-name.nc")
    assert report._title(fmriqa_io.load_analysis(path), str(path)) == "scan.nii.gz"


def test_main_falls_back_to_the_file_name(tmp_path, bare_analysis) -> None:
    from dataclasses import replace

    anonymous = replace(
        bare_analysis, provenance=replace(bare_analysis.provenance, scan="")
    )
    path = fmriqa_io.save_analysis(anonymous, tmp_path / "run-7.qa.nc")
    assert report._title(fmriqa_io.load_analysis(path), str(path)) == "run-7.qa.nc"


def test_version_flag_prints_and_exits(capsys) -> None:
    with pytest.raises(SystemExit) as info:
        report.report_main(["--version"])
    assert info.value.code == 0
    assert "fmri-qa-report" in capsys.readouterr().out


def test_html_is_required(capsys) -> None:
    with pytest.raises(SystemExit) as info:
        report.report_main(["scan.qa.nc"])
    assert info.value.code == 2
    err = capsys.readouterr().err
    assert "error:" in err
    assert "--html" in err


def test_help_renders(capsys) -> None:
    """`-h`, which argparse %-formats; see the core suite's twin."""
    with pytest.raises(SystemExit) as info:
        report.report_main(["-h"])
    assert info.value.code == 0
    assert "usage:" in capsys.readouterr().out


def test_a_wildcard_argument_is_expanded(tmp_path, analysis) -> None:
    """PowerShell hands `analyses/*.qa.nc` over with the `*` still in it."""
    fmriqa_io.save_analysis(analysis, tmp_path / "scan.qa.nc")
    html = tmp_path / "qa.html"
    rc = report.report_main([f"{tmp_path}/*.qa.nc", "--html", str(html)])
    assert rc == 0
    assert html.is_file()


def test_a_wildcard_matching_nothing_is_reported_not_dropped(tmp_path, capsys) -> None:
    """A pattern that names no analysis must fail, not render an empty report."""
    rc = report.report_main(
        [f"{tmp_path}/*.qa.nc", "--html", str(tmp_path / "qa.html")]
    )
    assert rc == 1
    assert "*.qa.nc" in capsys.readouterr().err


def test_a_reloaded_analysis_renders_identically(tmp_path, analysis) -> None:
    """The seam's payoff: a saved analysis is as good as a freshly computed one."""
    reloaded = fmriqa_io.load_analysis(
        fmriqa_io.save_analysis(analysis, tmp_path / "qa.nc")
    )
    live = render_run_page(analysis, title="Test run", report_version="report-test")
    disk = render_run_page(reloaded, title="Test run", report_version="report-test")
    assert live == disk


def test_a_blank_scan_with_an_unresolved_rdc_survives_the_file_and_renders(
    tmp_path,
) -> None:
    """An NaN curve is saved, loaded and drawn: the command writes a page."""
    analysis = q.analyze(
        q.QAScan(data=np.zeros((16, 16, 1, 10)), tr=2.0, pe_axis=1),
        q.AnalysisSettings(roi_size=3, trim_sec=0, detrend_order=0),
    )
    path = fmriqa_io.save_analysis(analysis, tmp_path / "blank.nc")
    html = tmp_path / "blank.html"
    assert report.report_main([str(path), "--html", str(html)]) == 0
    assert "Unavailable — estimator unresolved" in html.read_text(encoding="utf-8")


def _figure_fails(*_args: object, **_kwargs: object) -> str:
    raise RuntimeError("figure failure")


def test_a_failed_render_leaves_no_file(
    tmp_path, saved, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("fmriqa_report.formats.html.render_run_page", _figure_fails)
    html = tmp_path / "out" / "report.html"

    rc = report.report_main([saved, "--html", str(html)])

    assert rc == 1
    assert "figure failure" in capsys.readouterr().err
    assert not html.exists()
    assert not html.parent.exists()


def test_a_failed_render_leaves_an_existing_report_unchanged(
    tmp_path, saved, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Render first, then write: a render failure never reaches the destination."""
    monkeypatch.setattr("fmriqa_report.formats.html.render_run_page", _figure_fails)
    out = tmp_path / "out"
    out.mkdir()
    html = out / "report.html"
    html.write_text("previous report", encoding="utf-8")

    rc = report.report_main([saved, "--html", str(html)])

    assert rc == 1
    assert "figure failure" in capsys.readouterr().err
    assert html.read_text(encoding="utf-8") == "previous report"
    assert [path.name for path in out.iterdir()] == ["report.html"]
