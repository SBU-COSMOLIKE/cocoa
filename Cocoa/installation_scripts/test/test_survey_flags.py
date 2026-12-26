"""Exercise the survey flags without importing a survey or starting MPI."""

import os
from pathlib import Path
import subprocess

import pytest


FLAGS = Path(__file__).resolve().parents[1] / "flags_check.sh"


def check_flags(folder, root, mode, stage):
    """Source the checker from the submit folder with the required flags."""
    env = dict(PATH=os.environ["PATH"], ROOTDIR=str(root), LAST_STAGE=stage)
    for key in (
        "PYTHON3", "PYTHON_VERSION", "C_COMPILER", "CXX_COMPILER",
        "FORTRAN_COMPILER", "PIP3", "MPI_CC_COMPILER", "MPI_CXX_COMPILER",
        "CMAKE", "GIT",
    ):
        env[key] = "present"
    return subprocess.run(
        ["bash", "-c", 'source "$1" "$2"', "check", str(FLAGS), mode],
        cwd=folder, env=env, capture_output=True, text=True, timeout=10,
    )


@pytest.mark.parametrize("mode", ["--test-root", "--data-vector"])
def test_survey_uses_physical_checkout(tmp_path, mode):
    """A symlink to this checkout is valid. A different clone is not."""
    (tmp_path / ".local").mkdir()
    other = tmp_path / "second"
    (other / ".local").mkdir(parents=True)
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path, target_is_directory=True)
    assert check_flags(tmp_path, alias, mode, "0").returncode == 0
    mixed = check_flags(tmp_path, other, mode, "0")
    assert mixed.returncode != 0
    assert "Wrong Cocoa checkout" in mixed.stderr
    # Installation and compilation may start outside the Cocoa folder.
    assert check_flags(tmp_path, other, "", "-1").returncode == 0


@pytest.mark.parametrize("stage", ["", "0", "1", "9", "-1", "10", "typo"])
def test_data_vector_stop_stage(tmp_path, stage):
    """A requested preflight runs stage zero. No value can skip every stage."""
    (tmp_path / ".local").mkdir()
    result = check_flags(tmp_path, tmp_path, "--data-vector", stage)
    if stage in ("", "0", "1", "9"):
        assert result.returncode == 0
    else:
        assert result.returncode != 0
        assert "LAST_STAGE" in result.stderr
