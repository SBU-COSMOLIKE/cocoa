"""Source every package script with its skip key and check nothing changes.

A package script (setup_<name>.sh, compile_<name>.sh, unxv_<name>.sh) starts
by testing one key: IGNORE_<NAME>_CODE set (or, for an opt-in package such
as INSTALL_AXIE_CAMB_V2, its key unset) means "skip this package", and the
script returns 99. Because the script is sourced into the user's shell, the
skip must happen before the script defines anything: a skipped package must
leave the shell exactly as it was.

For each script the test sources it in a fresh bash, with the skip key
chosen to skip, and compares the shell before and after: the list of
variable names, the list of function names and the current folder. The
scripts that loop over projects (one key per project) are left out; their
own keys are checked by the projects' setup.

Run from the Cocoa folder (no installation and no network are needed):

    python -m pytest -p no:cacheprovider installation_scripts/test
"""
from pathlib import Path
import os
import re
import subprocess

import pytest


# This file sits in Cocoa/installation_scripts/test/.
SCRIPTS = Path(__file__).resolve().parents[1]

# Scripts that loop over several projects, each with its own key.
PROJECT_LOOPS = (
    "setup_cosmolike_projects.sh",
    "setup_private_projects.sh",
    "compile_all_projects.sh",
)

# The skip guard: -n KEY skips when KEY is set, -z KEY when KEY is unset.
GUARD = re.compile(r'^if \[\[? (-[nz]) "\$\{([A-Z0-9_]+)(:-)?\}" \]?\]; then$')

# The shell that sources one script. compgen -v and compgen -A function
# print every variable and function name; the two lists are taken before
# and after, and the variables this shell itself creates (before, status)
# are left out of the comparison.
SOURCE_AND_COMPARE = """
cd "$WORKDIR" || exit 96
before="$(compgen -v | sort; echo ---; compgen -A function | sort)"
source "$1"
status=$?
after="$(compgen -v | grep -v -x -e before -e status | sort; \
         echo ---; compgen -A function | sort)"
if [ "$before" != "$after" ]; then
  diff <(echo "$before") <(echo "$after") >&2
  exit 97
fi
if [ "$WORKDIR" != "$PWD" ]; then echo "folder changed to $PWD" >&2; exit 98; fi
exit "$status"
"""


def package_scripts():
    """List the package scripts that have a single skip key.

    Returns:
      a sorted list of Paths, without the project loops.
    """
    found = []
    for prefix in ("setup_", "compile_", "unxv_"):
        for script in SCRIPTS.glob(prefix + "*.sh"):
            if script.name not in PROJECT_LOOPS:
                found.append(script)
    return sorted(found)


def skip_key(
    script,  # package script to read
):
    """Read the skip key of a script and how it skips.

    Arguments:
      script = Path of the package script.
    Returns:
      (test, key): test is "-n" (skip when the key is set) or "-z" (skip
      when it is unset); key is the variable name.
    Raises:
      AssertionError when the first command is not a skip guard (the
      static checks name the rule).
    """
    for line in script.read_text().split("\n"):
        stripped = line.strip()
        if "" == stripped or stripped.startswith("#"):
            continue
        match = GUARD.match(stripped)
        assert match, f"{script.name}: the first command is not a skip guard"
        return match.group(1), match.group(2)
    raise AssertionError(f"{script.name} has no commands")


def script_name(
    path,  # package script
):
    """Name a test case after its script file."""
    return path.name


@pytest.mark.parametrize("script", package_scripts(), ids=script_name)
def test_skipped_script_leaves_shell_unchanged(tmp_path, script):
    """Source a script with its skip key and require 99 and an unchanged shell.

    Arguments:
      tmp_path = pytest's temporary folder, used as the working folder.
      script   = the package script.
    Raises:
      AssertionError with the shell's report: 97 means a variable or
      function was added or removed (the diff is shown), 98 means the
      folder changed, any other status means the script did not skip.
    """
    test, key = skip_key(script=script)
    env = dict(os.environ)
    env["WORKDIR"] = str(tmp_path)
    # ROOTDIR points at the empty folder: a script that runs past its
    # guard would fail on start_cocoa.sh or flags_check.sh, not skip
    env["ROOTDIR"] = str(tmp_path)
    if "-n" == test:
        env[key] = "1"
    else:
        env.pop(key, None)
    result = subprocess.run(
        ["bash", "-c", SOURCE_AND_COMPARE, "test", str(script)],
        env=env,
        capture_output=True,
        text=True,
    )
    assert 99 == result.returncode, (
        f"{script.name} with {key} chosen to skip returned "
        f"{result.returncode}, expected 99. {result.stderr}"
    )
