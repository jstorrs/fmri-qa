"""`fmri-qa-import` runs the shared import command under this project's name.

The command's own behavior is tested in mr-qa-common, beside it.
"""

import fmriqa_cli as cli


def test_the_import_command_ends_with_the_command_that_analyzes(
    tmp_path, capsys, fake_dcm2niix
) -> None:
    binary = fake_dcm2niix({"7_QA": {}})
    source, out = tmp_path / "dicom", tmp_path / "out"
    source.mkdir()
    argv = [str(source), "-o", str(out), "--dcm2niix", str(binary)]
    assert cli.import_main(argv) == 0
    assert f"# analyze with:  fmri-qa {out}/*.nii.gz" in capsys.readouterr().out
