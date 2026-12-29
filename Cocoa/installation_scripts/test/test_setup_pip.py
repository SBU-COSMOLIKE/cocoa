"""Tests for setup_pip.py, the pip launcher that setup_cocoa.sh gives its setup scripts.

setup_pip.py drops the retired NVIDIA index pypi.ngc.nvidia.com from pip's extra
indexes and then runs pip. The pip tests run the launcher in a real subprocess with a
temporary home folder, its own pip settings and an empty requirements file, so pip
installs nothing. The helper reads pip's "Looking in indexes:" line,
which lists the indexes pip would search. The pip.conf files of the machine must
not change that line.
"""

import os
from pathlib import Path
import subprocess
import sys

import pytest


LAUNCHER = Path(__file__).resolve().parents[1] / "setup_pip.py"
NGC = "https://pypi.ngc.nvidia.com"
GIT_LFS = "https://packagecloud.io/github/git-lfs/pypi/simple"
MIRROR = "https://mirror.example.org/simple"


def pip_indexes(tmp_path, settings, command="install", *args, **overrides):
    """Run setup_pip.py with temporary pip settings and return the indexes pip reports."""
    config = tmp_path / "pip.conf"
    if settings:
        # pip ranks an [install] or [download] value above [global]. A blank
        # "extra-index-url =" in this file replaces that value from the machine's own
        # pip.conf files. pip then skips the empty value and falls back to [global].
        if f"[{command}]" not in settings:
            settings += f"\n[{command}]\nextra-index-url =\n"
        config.write_text(settings)
    requirements = tmp_path / "empty.txt"
    requirements.write_text("")
    env = dict(
        HOME=str(tmp_path), XDG_CONFIG_DIRS=str(tmp_path), PATH=os.environ["PATH"],
        PIP_CONFIG_FILE=str(config) if settings else os.devnull,
        PIP_INDEX_URL=MIRROR, PIP_NO_INDEX="0", PIP_QUIET="0",
        PIP_DISABLE_PIP_VERSION_CHECK="1", **overrides,
    )
    result = subprocess.run(
        [sys.executable, "-B", str(LAUNCHER), command, "--no-cache-dir",
         "--disable-pip-version-check", "-r", str(requirements), *args],
        env=env, cwd=tmp_path, text=True, capture_output=True, check=True, timeout=30,
    )
    if settings:
        assert config.read_text() == settings
    assert "test-password" not in result.stdout + result.stderr
    prefix = "Looking in indexes: "
    lines = [line[len(prefix):] for line in result.stdout.splitlines()
             if line.startswith(prefix)]
    if "--no-index" in args:
        assert not lines
        return []
    indexes, = lines
    return indexes.split(", ")


def test_sbu_configuration(tmp_path):
    """A pip.conf like SBU's keeps the Git LFS index and loses the NVIDIA index."""
    settings = f"""[global]
extra-index-url = {GIT_LFS}
    {NGC}
no-cache-dir = true
trusted-host = pypi.ngc.nvidia.com
"""
    assert pip_indexes(tmp_path, settings) == [MIRROR, GIT_LFS]


@pytest.mark.parametrize("url", [
    NGC, NGC + "/", "http://pypi.ngc.nvidia.com/simple",
    "https://PYPI.NGC.NVIDIA.COM.:443/simple",
])
def test_only_retired_index(tmp_path, url):
    """The NVIDIA URL alone, in each tested spelling, leaves no extra index."""
    assert pip_indexes(tmp_path, f"[global]\nextra-index-url = {url}\n") == [MIRROR]


def test_install_and_download_have_separate_overrides(tmp_path):
    """install and download each filter the extra indexes of their own section."""
    other = "https://download.example.org/simple"
    settings = f"""[global]
extra-index-url = {NGC}
[install]
extra-index-url = {GIT_LFS}
[download]
extra-index-url = {NGC} {other}
"""
    assert pip_indexes(tmp_path, settings, "install") == [MIRROR, GIT_LFS]
    assert pip_indexes(tmp_path, settings, "download") == [MIRROR, other]


def test_environment_priority_and_explicit_gpu_index(tmp_path):
    """PIP_EXTRA_INDEX_URL beats pip.conf. Lookalike hosts and the PyTorch index stay."""
    gpu = "https://download.pytorch.org/whl/cu118"
    private = "https://user:test-password@private.example.org/simple"
    other = "https://pypi.ngc.nvidia.com.example.org/simple"
    indexes = pip_indexes(
        tmp_path, f"[install]\nextra-index-url = {GIT_LFS}\n",
        "install", "--extra-index-url", gpu,
        PIP_EXTRA_INDEX_URL=f"{private} {NGC} {other}",
    )
    assert indexes == [MIRROR, "https://user:****@private.example.org/simple", other, gpu]
    settings = f"[global]\nextra-index-url = {GIT_LFS}\n"
    assert pip_indexes(tmp_path, settings, PIP_EXTRA_INDEX_URL=NGC) == [MIRROR]


def test_unrelated_index_settings_are_unchanged(tmp_path):
    """A configuration without the NVIDIA index reaches pip unchanged."""
    assert pip_indexes(tmp_path, "") == [MIRROR]
    settings = f"[global]\nextra-index-url = {GIT_LFS}\n"
    assert pip_indexes(tmp_path, settings) == [MIRROR, GIT_LFS]
    assert pip_indexes(tmp_path, settings, "install", "--no-index") == []


@pytest.mark.parametrize("debug", ["", "1"])
def test_runner_scopes_launcher_to_setup_subshell(tmp_path, debug):
    """setup_cocoa.sh sets PIP3 to setup_pip.py only inside each setup subshell."""
    scripts = tmp_path / "installation_scripts"
    scripts.mkdir()
    (scripts / "probe.sh").write_text(
        'printf "%s\\n" "$PIP3"\nreturn 55\n'
    )
    runner = (LAUNCHER.parents[1] / "setup_cocoa.sh").read_text()
    start = runner.index("declare -i ERRORCODE=0")
    loop = runner[start:runner.index("unset_all_cip\npbottom2", start)]
    setup = """
cdroot() { cd "$ROOTDIR"; }
save_cache() { :; }
PIP3="$PYTHON3 -m pip"
SCRIPTS=(probe.sh)
CACHE=(0)
"""
    result = subprocess.run(
        ["bash", "-c", setup + loop + 'printf "%s\\n" "$PIP3" "${CACHE[0]}"'],
        env=dict(PATH=os.environ["PATH"], ROOTDIR=str(tmp_path),
                 PYTHON3=sys.executable, COCOA_OUTPUT_DEBUG=debug),
        text=True, capture_output=True, check=True,
    )
    assert result.stdout.splitlines() == [
        f"{sys.executable} {scripts / LAUNCHER.name}", f"{sys.executable} -m pip", "1",
    ]
