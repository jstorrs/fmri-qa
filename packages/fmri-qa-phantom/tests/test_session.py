"""A written session, read back and analyzed by the QA it was made to check."""

import ast
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from mrqa_scan_kit.marks import find_marks

import fmriqa
import fmriqa_phantom
from fmriqa.settings import AnalysisSettings
from fmriqa_io import load_scan
from fmriqa_phantom.cli import main


@pytest.fixture(scope="module")
def session(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A full-size FBIRN session with every graded fault at a known size."""
    directory = tmp_path_factory.mktemp("session")
    faults = "--snr 300 --instability 0.25 --drift 1.5 --ghost 3 --shift 0.6"
    assert main([str(directory), *faults.split()]) == 0
    return directory


def test_the_qa_reads_back_the_settings(session: Path) -> None:
    truth = json.loads((session / "ground-truth.json").read_text())
    for flip in (77, 10):
        scan = load_scan(session / f"fbirn_flip{flip}.nii.gz")
        m = fmriqa.analyze(scan).measurements
        expected = truth["expected"][f"fbirn_flip{flip}"]
        assert m.snr == pytest.approx(expected["snr"], rel=0.08)
        assert m.sfnr == pytest.approx(expected["sfnr"], rel=0.08)
        assert m.drift_pct == pytest.approx(expected["drift_pct"], rel=0.1)


def test_the_mark_is_found_without_the_sidecar_and_left_out(session: Path) -> None:
    scan = load_scan(session / "fbirn_flip77.nii.gz")
    unnamed = replace(scan, meta=replace(scan.meta, manufacturer="Acme"))
    analysis = fmriqa.analyze(unnamed, AnalysisSettings(center="phantom"))
    assert analysis.provenance.simulated
    assert analysis.provenance.slice_index in (14, 15)
    mask = find_marks(scan.data[:, :, 15].mean(axis=-1)).mask
    images = analysis.images
    assert images.signal[mask].max() > 0.8 * images.signal.max()  # still shown
    for region in (images.phantom_mask, images.ghost.pe_ghost, images.ghost.ro_ghost):
        assert region.any()
        assert not (region & mask).any()
    assert not images.fluctuation_noise[mask].any()


def test_the_tags_read_the_right_way_round_as_displayed(session: Path) -> None:
    volume = load_scan(session / "fbirn_flip77.nii.gz").data[..., 0]
    tags = find_marks(volume.transpose(2, 1, 0)[:, ::-1]).tags
    assert [tag.id for tag in tags] == [583, 584, 585, 586]


def test_hilo_separates_the_noise(session: Path) -> None:
    result = fmriqa.run_hilo(
        load_scan(session / "fbirn_flip77.nii.gz"),
        load_scan(session / "fbirn_flip10.nii.gz"),
    )
    # 1 / 0.25%; the std of 198 draws is good to 5%.
    assert result.instability_fsnr == pytest.approx(400, rel=0.15)
    assert result.thermal_fsnr == pytest.approx(300, rel=0.08)


def test_the_files_describe_the_acquisition(session: Path) -> None:
    scan = load_scan(session / "fbirn_flip10.nii.gz")
    assert scan.data.shape == (64, 64, 30, 200)
    assert scan.tr == pytest.approx(2.0)
    assert scan.pe_axis == 1
    assert scan.stored_integer
    assert scan.meta.voxel_mm == pytest.approx((3.4375, 3.4375, 5.0))
    assert (scan.meta.flip_angle, scan.meta.te) == (10.0, 0.03)
    assert scan.meta.slice_thickness == 4.0
    assert scan.meta.manufacturer == "Synthetic"
    # The phantom's center is the world origin.
    center = np.linalg.inv(scan.affine) @ [0, 0, 0, 1]
    assert center[:3] == pytest.approx([32, 32, 14.5])


def test_first_birn_at_1p5_tesla(tmp_path: Path) -> None:
    args = ["--protocol", "first-birn", "--field", "1.5", "--volumes", "3"]
    assert main([str(tmp_path / "new"), *args]) == 0
    scan = load_scan(tmp_path / "new" / "first-birn_flip90.nii.gz")
    assert scan.data.shape == (64, 64, 27, 3)
    assert (scan.meta.te, scan.meta.field_strength) == (0.04, 1.5)


def test_existing_files_need_force(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = [str(tmp_path), "--protocol", "first-birn", "--volumes", "2"]
    assert main(args) == 0
    before = (tmp_path / "first-birn_flip90.nii.gz").read_bytes()
    assert main(args) == 1
    assert "--force" in capsys.readouterr().err
    assert main([*args, "--force"]) == 0
    # The same settings give the same file.
    assert (tmp_path / "first-birn_flip90.nii.gz").read_bytes() == before


def test_a_bad_setting_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([str(tmp_path / "out"), "--volumes", "3", "--diameter", "300"]) == 1
    assert "diameter_mm" in capsys.readouterr().err
    assert not list(tmp_path.rglob("*.nii.gz"))


def test_the_simulator_imports_no_qa_package() -> None:
    qa = {"fmriqa", "fmriqa_io", "fmriqa_cli", "fmriqa_report", "fmriqa_launcher"}
    for path in Path(fmriqa_phantom.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            assert not qa & {name.split(".")[0] for name in names}, path
