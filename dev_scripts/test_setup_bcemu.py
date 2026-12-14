"""Exercise BCemu setup with a temporary package and no network access.

The fake downloader returns successfully even when it omits a model file.
Its loaders open every file, so setup must check the installed package before
returning the cacheable status 55. All files stay in a temporary Cocoa tree.

From an activated Cocoa/ folder run python ../dev_scripts/test_setup_bcemu.py.
An optional script path lets the same test exercise another installer revision.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


SCRIPT = Path(__file__).resolve().parents[1] / 'Cocoa/installation_scripts/setup_bcemu.sh'
if len(sys.argv) == 2:
    SCRIPT = Path(sys.argv[1]).resolve()

PICKLE = 'kpls_emulator_z0_nComp3.pkl'
TRANSFORM = 'BCemu2025_transforms_z0.00_q2_1.00.npz'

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
    if model_name == 'BCemu2021':
        names = FILES_2021
    else:
        names = FILES_2025
    for name in names:
        path = DATA / name
        if name == os.environ.get('BCEMU_SKIP_FILE'):
            continue
        if name == os.environ.get('BCEMU_SKIP_ONCE_FILE'):
            marker = DATA / '.skipped_once'
            if not marker.exists():
                marker.write_text(name)
                continue
        if path.exists():
            continue
        if name == 'BCemu2025_meta.json':
            path.write_text(json.dumps({'z_grid': [0.0], 'q2_grid': [1.0]}))
        else:
            path.write_bytes(b'fixture model')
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
        assert backend == 'numpy'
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
if [ "$mode" = --models-only ]; then
  source "$script" --models-only
else
  source "$script"
fi
status=$?
echo "setup status $status"
if [ "$status" != "$EXPECTED" ]; then exit "$status"; fi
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
    base,  # temporary parent directory
    name,  # scenario name
):
    """Stage a local package in a private Cocoa checkout.

    Arguments:
      base = temporary directory shared by the test cases.
      name = subdirectory for this case.
    Returns:
      Path to this case's Cocoa directory.
    Side effects:
      Writes the test package and the local installer under base.
    """
    root = base / name
    package = root / 'external_modules/code/bcemu'
    source = package / 'src/BCemu'
    source.mkdir(parents=True)
    (root / 'installation_scripts').mkdir()
    (root / 'installation_scripts/flags_check.sh').write_text('return 0\n')
    (source / '__init__.py').write_text(
        'from .loaders import BCM_7param, BCemu2025\n'
    )
    (source / 'download.py').write_text(DOWNLOAD)
    (source / 'loaders.py').write_text(LOADERS)
    # No revision is requested. The directory identifies an existing checkout
    # and GIT=false below rejects any attempt to use Git from this fixture.
    (package / '.git').mkdir()
    pip = root / 'pip-local'
    pip.write_text(PIP)
    pip.chmod(0o755)
    return root


def run_case(
    root,  # isolated Cocoa tree
    *,
    skip='',  # file the downloader always omits
    skip_once='',  # file omitted on only the first attempt
    models_only=False,  # cached setup path
    ignored=False,  # setup ignore key
    expected=55,  # required shell status
):
    """Run the real sourced installer in a private shell and check cleanup.

    Arguments:
      root = the test installation from make_tree.
      skip, skip_once = absent filename on all attempts or only the first.
      models_only = preserve the installed package during a repair.
      ignored = set Cocoa's BCemu opt-out.
      expected = expected setup status, 55 on success, 1 on failure, 99 on skip.
    Returns:
      None. A different status raises AssertionError.
    Side effects:
      Runs Bash and records downloads and installs under root.
    """
    version = f'{sys.version_info.major}.{sys.version_info.minor}'
    env = dict(
        PATH=os.environ['PATH'],
        HOME=str(root),
        EXPECTED=str(expected),
        ROOTDIR=str(root),
        BCEMU_PACKAGE=str(root / 'external_modules/code/bcemu'),
        BCEMU_NAME='bcemu',
        BCEMU_URL=str(root / 'external_modules/code/bcemu'),
        BCEMU_SKIP_FILE=skip,
        BCEMU_SKIP_ONCE_FILE=skip_once,
        BCEMU_DOWNLOAD_LOG=str(root / 'download.log'),
        IGNORE_BCEMU_CODE='1' if ignored else '',
        GIT='false',
        GIT_ALLOW_PROTOCOL='file',
        GIT_TERMINAL_PROMPT='0',
        GIT_NETWORK_MAX_ATTEMPTS='1',
        GIT_NETWORK_RETRY_DELAY='0',
        PIP3=str(root / 'pip-local'),
        PYTHON3=sys.executable,
        PYTHON_VERSION=version,
        PYTHONPATH='',
        PYTHONDONTWRITEBYTECODE='1',
        C_COMPILER='true',
        CXX_COMPILER='true',
        OUT1=str(root / 'out.log'),
        OUT2=str(root / 'err.log'),
        EC3='PIP INSTALL',
    )
    mode = '--models-only' if models_only else ''
    result = subprocess.run(
        ['bash', '-c', SHELL, 'test', str(SCRIPT), mode],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert expected == result.returncode, (
        root.name, expected, result.returncode, result.stdout, result.stderr,
        (root / 'err.log').read_text() if (root / 'err.log').exists() else '',
    )


with tempfile.TemporaryDirectory() as temporary:
    base = Path(temporary)
    ignored = make_tree(base=base, name='ignored')
    run_case(
        root=ignored,
        ignored=True,
        expected=99,
    )
    assert not (ignored / 'pip.log').exists()

    missing_2025 = make_tree(base=base, name='missing_2025')
    run_case(
        root=missing_2025,
        skip=TRANSFORM,
        expected=1,
    )
    assert TRANSFORM in (missing_2025 / 'err.log').read_text()

    missing_2021 = make_tree(base=base, name='missing_2021')
    run_case(
        root=missing_2021,
        skip=PICKLE,
        expected=1,
    )
    assert PICKLE in (missing_2021 / 'err.log').read_text()

    repair = make_tree(base=base, name='no_installed_package')
    run_case(
        root=repair,
        models_only=True,
        expected=1,
    )
    assert not (repair / 'pip.log').exists()

    transient = make_tree(base=base, name='transient')
    run_case(root=transient, skip_once=TRANSFORM)
    assert (transient / 'download.log').read_text().splitlines() == [
        'BCemu2021',
        'BCemu2025',
        'BCemu2021',
        'BCemu2025',
    ]

    complete = make_tree(base=base, name='complete')
    run_case(root=complete)
    installed = complete / 'pip.log'
    assert installed.read_text().splitlines() == ['install']
    data = complete / 'external_modules/code/bcemu/src/BCemu/input_data'
    local_data = complete / (
        f'.local/lib/python{sys.version_info.major}.{sys.version_info.minor}'
        '/site-packages/BCemu/input_data'
    )
    assert not data.exists(), 'fixture wrote to source checkout'
    preserved = local_data / PICKLE
    preserved.write_bytes(b'preserved model')
    (local_data / TRANSFORM).unlink()
    run_case(root=complete, models_only=True)
    assert b'preserved model' == preserved.read_bytes()
    assert (local_data / TRANSFORM).exists()
    assert installed.read_text().splitlines() == ['install']

    print('PASS: complete, missing, retry, ignored, cached repair, cleanup')
