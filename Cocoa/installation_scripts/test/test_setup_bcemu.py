"""Run setup_bcemu.sh with a fake BCemu package and no network access.

BCemu is a baryonic-feedback emulator whose trained model files are
downloaded after the package is installed. setup_bcemu.sh installs the
package into Cocoa's .local folder, then calls BCemu's own downloader. A
downloader can return normally and still miss a file (a dropped transfer),
so the script loads every model before it returns 55, the status the runner
caches as "done". A missing file must make the setup fail, and a second
download attempt must repair a transient miss.

The test builds a private Cocoa folder holding a fake BCemu package: its
downloader writes small stand-in model files (and can skip one on purpose),
and its loaders open every file, as the real loaders do. A fake pip copies
the package into .local. Git is replaced by `false`, so any attempt to clone
fails. After each run the shell checks that the script left no variable,
function or changed folder behind.

Run from the Cocoa folder (no installation and no network are needed):

    python -m pytest -p no:cacheprovider installation_scripts/test
"""
from pathlib import Path
import os
import subprocess
import sys


# This file sits in Cocoa/installation_scripts/test/.
SCRIPT = Path(__file__).resolve().parents[1] / "setup_bcemu.sh"

# One BCemu2021 model and one BCemu2025 transform: the files the tests skip.
PICKLE = "kpls_emulator_z0_nComp3.pkl"
TRANSFORM = "BCemu2025_transforms_z0.00_q2_1.00.npz"

# The texts below are the fake package (DOWNLOAD, LOADERS), the fake pip
# (PIP) and the shell that sources the script and checks for leftovers
# (SHELL). The downloader writes every requested file except the one named
# in BCEMU_SKIP_FILE (always) or BCEMU_SKIP_ONCE_FILE (first call only).
DOWNLOAD = '''from pathlib import Path
import json
import os

DATA = Path(__file__).parent / 'input_data'
FILES_2021 = [
    'kpls_emulator_z0_nComp3.pkl',
    'kpls_emulator_z0p5_nComp3.pkl',
    'kpls_emulator_z1_nComp3.pkl',
    'kpls_emulator_z1p5_nComp3.pkl',
    'kpls_emulator_z2_nComp3.pkl',
]
FILES_2025 = [
    'BCemu2025_meta.json',
    'BCemu2025_emulator_z0.00_q2_1.00.msgpack',
    'BCemu2025_transforms_z0.00_q2_1.00.npz',
]


def download_emulators(model_name):
    """Write the requested files except for the simulated transfer failure."""
    DATA.mkdir(exist_ok=True)
    with open(os.environ['BCEMU_DOWNLOAD_LOG'], 'a') as log:
        log.write(model_name + '\\n')
    if 'BCemu2021' == model_name:
        names = FILES_2021
    else:
        names = FILES_2025
    for name in names:
        path = DATA / name
        if os.environ.get('BCEMU_SKIP_FILE') == name:
            continue
        if os.environ.get('BCEMU_SKIP_ONCE_FILE') == name:
            marker = DATA / '.skipped_once'
            if not marker.exists():
                marker.write_text(name)
                continue
        if path.exists():
            continue
        if 'BCemu2025_meta.json' == name:
            path.write_text(json.dumps({'z_grid': [0.0], 'q2_grid': [1.0]}))
        else:
            path.write_bytes(b'test model')
'''

LOADERS = '''from pathlib import Path
import json

DATA = Path(__file__).parent / 'input_data'


class BCM_7param:
    """Represent the five BCemu2021 redshift models."""

    def __init__(
        self,
        verbose=False,  # the production loader accepts a verbosity flag
    ):
        """Try to read all five files and propagate any missing-file error."""
        for redshift in ('0', '0p5', '1', '1p5', '2'):
            name = 'kpls_emulator_z' + redshift + '_nComp3.pkl'
            (DATA / name).read_bytes()


class BCemu2025:
    """Read the model grid from metadata, as the installed package does."""

    def __init__(
        self,
        backend='numpy',  # same backend as the bfmt likelihood
        model_dir=None,  # local directory of the downloaded models
    ):
        """Require both the weights and the transform at each grid point."""
        assert 'numpy' == backend
        if model_dir is None:
            directory = DATA
        else:
            directory = Path(model_dir)
        meta = json.loads((directory / 'BCemu2025_meta.json').read_text())
        for z in meta['z_grid']:
            for q2 in meta['q2_grid']:
                stem = f'z{z:.2f}_q2_{q2:.2f}'
                (directory / ('BCemu2025_emulator_' + stem + '.msgpack')).read_bytes()
                (directory / ('BCemu2025_transforms_' + stem + '.npz')).read_bytes()
'''

PIP = '''#!/bin/bash
prefix=""
for arg in "$@"; do
  case "$arg" in --prefix=*) prefix="${arg#--prefix=}";; esac
done
[ -n "$prefix" ] || exit 2
destination="$prefix/lib/python${PYTHON_VERSION}/site-packages"
mkdir -p "$destination" || exit 2
cp -R "$BCEMU_PACKAGE/src/BCemu" "$destination/BCemu" || exit 2
echo install >> "$ROOTDIR/pip.log"
'''

SHELL = '''
cdroot() { cd "$ROOTDIR"; }
ptop() { :; }
pbottom() { :; }
fail_script_msg() { echo "$*" >&2; }
script="$1"
mode="$2"
set --
if [ --models-only = "$mode" ]; then
  source "$script" --models-only
else
  source "$script"
fi
status=$?
echo "setup status $status"
if [ "$EXPECTED" != "$status" ]; then exit "$status"; fi
for name in REQUESTED_REF SETUP_NEW_CLONE URL CCIL ECODEF FOLDER PACKDIR PLIB; do
  if declare -p "$name" >/dev/null 2>&1; then
    echo "leaked variable: $name" >&2; exit 97
  fi
done
for name in gitclone gitfetch error cdfolder bcemu_models unset_env_vars unset_all; do
  if declare -F "$name" >/dev/null; then echo "leaked function: $name" >&2; exit 97; fi
done
[ "$(pwd -P)" = "$(cd "$ROOTDIR" && pwd -P)" ] || exit 97
exit "$status"
'''


def make_tree(
    base,  # temporary parent folder
    name,  # scenario name
):
    """Stage a fake BCemu checkout in a private Cocoa folder.

    Arguments:
      base = the temporary folder shared by the scenarios.
      name = this scenario's subfolder.
    Returns:
      the Path of this scenario's Cocoa folder.
    Side effects:
      writes the fake package, a fake pip and flags_check.sh under base.
    """
    root = base / name
    package = root / "external_modules/code/bcemu"
    source = package / "src/BCemu"
    source.mkdir(parents=True)
    (root / "installation_scripts").mkdir()
    (root / "installation_scripts/flags_check.sh").write_text("return 0\n")
    (source / "__init__.py").write_text(
        "from .loaders import BCM_7param, BCemu2025\n"
    )
    (source / "download.py").write_text(DOWNLOAD)
    (source / "loaders.py").write_text(LOADERS)
    # An existing checkout and no requested revision: the script skips the
    # clone; GIT=false below makes any Git call fail.
    (package / ".git").mkdir()
    pip = root / "pip-local"
    pip.write_text(PIP)
    pip.chmod(0o755)
    return root


def run_case(
    root,  # the scenario's Cocoa folder
    skip="",  # model file the downloader always omits
    skip_once="",  # model file omitted only on the first download
    models_only=False,  # True runs setup_bcemu.sh --models-only
    ignored=False,  # True sets IGNORE_BCEMU_CODE
    expected=55,  # required status of the sourced script
):
    """Source the real setup_bcemu.sh in a private shell and check cleanup.

    Arguments:
      root        = the Cocoa folder from make_tree.
      skip        = file name the downloader never writes.
      skip_once   = file name missing only on the first download.
      models_only = repair the model files of an installed package only.
      ignored     = set Cocoa's BCemu opt-out key.
      expected    = 55 on success, 1 on failure, 99 when skipped.
    Returns:
      None.
    Raises:
      AssertionError with the script's output when the status differs.
    Side effects:
      runs bash; the fake pip and downloader write logs under root.
    """
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(root),
        "EXPECTED": str(expected),
        "ROOTDIR": str(root),
        "BCEMU_PACKAGE": str(root / "external_modules/code/bcemu"),
        "BCEMU_NAME": "bcemu",
        "BCEMU_URL": str(root / "external_modules/code/bcemu"),
        "BCEMU_SKIP_FILE": skip,
        "BCEMU_SKIP_ONCE_FILE": skip_once,
        "BCEMU_DOWNLOAD_LOG": str(root / "download.log"),
        "IGNORE_BCEMU_CODE": "1" if ignored else "",
        "GIT": "false",
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_NETWORK_MAX_ATTEMPTS": "1",
        "GIT_NETWORK_RETRY_DELAY": "0",
        "PIP3": str(root / "pip-local"),
        "PYTHON3": sys.executable,
        "PYTHON_VERSION": version,
        "PYTHONPATH": "",
        "PYTHONDONTWRITEBYTECODE": "1",
        "C_COMPILER": "true",
        "CXX_COMPILER": "true",
        "OUT1": str(root / "out.log"),
        "OUT2": str(root / "err.log"),
        "EC3": "PIP INSTALL",
    }
    mode = "--models-only" if models_only else ""
    result = subprocess.run(
        ["bash", "-c", SHELL, "test", str(SCRIPT), mode],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
    )
    errors = ""
    if (root / "err.log").exists():
        errors = (root / "err.log").read_text()
    assert expected == result.returncode, (
        f"{root.name}: expected {expected}, got {result.returncode}\n"
        f"{result.stdout}\n{result.stderr}\n{errors}"
    )


def test_ignore_key_skips_everything(tmp_path):
    """Check that IGNORE_BCEMU_CODE returns 99 before installing anything."""
    root = make_tree(base=tmp_path, name="ignored")
    run_case(root=root, ignored=True, expected=99)
    assert not (root / "pip.log").exists()


def test_missing_2025_transform_fails(tmp_path):
    """Check that a BCemu2025 transform the downloader never writes fails setup."""
    root = make_tree(base=tmp_path, name="missing_2025")
    run_case(root=root, skip=TRANSFORM, expected=1)
    assert TRANSFORM in (root / "err.log").read_text()


def test_missing_2021_model_fails(tmp_path):
    """Check that a BCemu2021 model the downloader never writes fails setup."""
    root = make_tree(base=tmp_path, name="missing_2021")
    run_case(root=root, skip=PICKLE, expected=1)
    assert PICKLE in (root / "err.log").read_text()


def test_models_only_needs_an_installed_package(tmp_path):
    """Check that --models-only fails, and installs nothing, without a package."""
    root = make_tree(base=tmp_path, name="no_installed_package")
    run_case(root=root, models_only=True, expected=1)
    assert not (root / "pip.log").exists()


def test_transient_miss_is_downloaded_again(tmp_path):
    """Check that a file missing on the first download is fetched on the second.

    The download log shows both models requested twice: the first pass,
    then the repair pass after the load check found the gap.
    """
    root = make_tree(base=tmp_path, name="transient")
    run_case(root=root, skip_once=TRANSFORM)
    downloads = (root / "download.log").read_text().splitlines()
    assert ["BCemu2021", "BCemu2025", "BCemu2021", "BCemu2025"] == downloads


def test_complete_install_and_models_only_repair(tmp_path):
    """Install once, then repair one deleted model with --models-only.

    The install writes the models into .local (never into the source
    checkout). The repair restores the deleted transform, keeps the other
    files as they are and does not reinstall the package.
    """
    root = make_tree(base=tmp_path, name="complete")
    run_case(root=root)
    installed = root / "pip.log"
    assert ["install"] == installed.read_text().splitlines()
    source_data = root / "external_modules/code/bcemu/src/BCemu/input_data"
    assert not source_data.exists(), "the models belong in .local, not the checkout"
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    local_data = root / f".local/lib/python{version}/site-packages/BCemu/input_data"
    preserved = local_data / PICKLE
    preserved.write_bytes(b"preserved model")
    (local_data / TRANSFORM).unlink()
    run_case(root=root, models_only=True)
    assert b"preserved model" == preserved.read_bytes()
    assert (local_data / TRANSFORM).exists()
    assert ["install"] == installed.read_text().splitlines()
