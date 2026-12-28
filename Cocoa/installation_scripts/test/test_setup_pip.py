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
    config = tmp_path / "pip.conf"
    config.write_text(settings)
    requirements = tmp_path / "empty.txt"
    requirements.write_text("")
    env = dict(HOME=str(tmp_path), PATH=os.environ["PATH"], PIP_CONFIG_FILE=str(config),
               PIP_INDEX_URL=MIRROR, PIP_DISABLE_PIP_VERSION_CHECK="1", **overrides)
    result = subprocess.run(
        [sys.executable, "-B", str(LAUNCHER), command, "--no-cache-dir",
         "--disable-pip-version-check", "-r", str(requirements), *args],
        env=env, cwd=tmp_path, text=True, capture_output=True, check=True, timeout=30,
    )
    assert config.read_text() == settings
    assert "test-password" not in result.stdout + result.stderr
    indexes, = [line for line in result.stdout.splitlines() if line.startswith("Looking in indexes: ")]
    return indexes.split(": ", 1)[1].split(", ")


def test_sbu_configuration(tmp_path):
    settings = f"""[global]
extra-index-url = {GIT_LFS}
    {NGC}
no-cache-dir = true
trusted-host = pypi.ngc.nvidia.com
"""
    assert pip_indexes(tmp_path, settings) == [MIRROR, GIT_LFS]


@pytest.mark.parametrize("url", [NGC, NGC + "/", "https://PYPI.NGC.NVIDIA.COM.:443/simple"])
def test_only_retired_index(tmp_path, url):
    assert pip_indexes(tmp_path, f"[global]\nextra-index-url = {url}\n") == [MIRROR]


def test_install_and_download_have_separate_overrides(tmp_path):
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
    gpu = "https://download.pytorch.org/whl/cu118"
    private = "https://user:test-password@private.example.org/simple"
    other = "https://pypi.ngc.nvidia.com.example.org/simple"
    indexes = pip_indexes(
        tmp_path, f"[install]\nextra-index-url = {GIT_LFS}\n",
        "install", "--extra-index-url", gpu,
        PIP_EXTRA_INDEX_URL=f"{private} {NGC} {other}",
    )
    assert indexes == [MIRROR, "https://user:****@private.example.org/simple", other, gpu]


def test_unrelated_index_settings_are_unchanged(tmp_path):
    assert pip_indexes(tmp_path, "") == [MIRROR]
    assert pip_indexes(tmp_path, f"[global]\nextra-index-url = {GIT_LFS}\n") == [MIRROR, GIT_LFS]


@pytest.mark.parametrize("debug", ["", "1"])
def test_runner_scopes_launcher_to_setup_subshell(tmp_path, debug):
    scripts = tmp_path / "installation_scripts"
    scripts.mkdir()
    (scripts / "probe.sh").write_text(
        'printf "%s\\n" "$PIP3"\nreturn 55\n'
    )
    runner = (LAUNCHER.parents[1] / "setup_cocoa.sh").read_text()
    loop = runner[runner.index("declare -i ERRORCODE=0"):runner.index("unset_all_cip\npbottom2")]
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
