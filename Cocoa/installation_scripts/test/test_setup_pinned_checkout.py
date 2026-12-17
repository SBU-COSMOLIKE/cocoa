"""Run setup_pyspk.sh and setup_fbre.sh against a local Git repository.

A setup script clones its package at a pinned revision (a commit, branch or
tag named in set_installation_options.sh). On a rerun it must reuse the
existing checkout: no network access when the pinned commit is already
there, a fetch only when it is missing, and a clear failure when the folder
is not a Git checkout at all.

The test runs the real scripts. A temporary folder plays the Cocoa folder,
a local repository with two commits plays GitHub, and small shell functions
stand in for Cocoa's message helpers (ptop, pbottom, fail_script_msg).
Clone, fetch and checkout are real Git commands. A wrapper in front of git
records every fetch and can refuse it, to simulate a network failure.

pyspk and fbre share the same script layout, so one test covers both.

Run from the Cocoa folder (no installation and no network are needed):

    python -m pytest -p no:cacheprovider installation_scripts/test
"""
from pathlib import Path
import os
import subprocess

import pytest


# This file sits in Cocoa/installation_scripts/test/.
SCRIPTS = Path(__file__).resolve().parents[1]

# Each case: the package folder name and the prefix of its keys.
PACKAGES = (
    ("pyspk", "PYSPK"),
    ("fbre", "FBRE"),
)

# A git command that records each fetch in $FETCH_LOG and refuses it when
# DENY_FETCH=1 (status 42), then runs the real git from PATH.
GIT_WRAPPER = """#!/bin/bash
if [ fetch = "$1" ]; then
  echo fetch >> "$FETCH_LOG"
  if [ 1 = "$DENY_FETCH" ]; then exit 42; fi
fi
exec git "$@"
"""

# The shell that sources the script. It defines the Cocoa helpers the script
# calls, then checks that the script left none of its variables behind:
# <PREFIX>_REQUESTED_REF is the script's own variable, so a leak exits 98.
SOURCE_SCRIPT = """
cdroot() { cd "$ROOTDIR"; }
ptop() { :; }
pbottom() { :; }
fail_script_msg() { echo "$*" >&2; }
source "$1"
status=$?
if declare -p "${PREFIX}_REQUESTED_REF" >/dev/null 2>&1; then exit 98; fi
exit "$status"
"""


def git(
    folder,  # repository folder
    *arguments,  # the git subcommand and its arguments
):
    """Run one git command in a folder and return its output without newline.

    Arguments:
      folder    = Path of the repository.
      arguments = the git subcommand and its arguments, as strings.
    Returns:
      the command's standard output, stripped.
    Raises:
      subprocess.CalledProcessError when git fails.
    """
    command = ["git", "-C", str(folder)]
    command.extend(arguments)
    output = subprocess.check_output(command, text=True)
    return output.strip()


def make_remote(
    base,  # temporary parent folder
):
    """Create the local repository that plays GitHub, with two commits.

    Arguments:
      base = Path of the temporary folder.
    Returns:
      (remote Path, first commit hash, second commit hash).
    """
    remote = base / "remote"
    remote.mkdir()
    git(remote, "init", "-q")
    git(remote, "config", "user.name", "Test")
    git(remote, "config", "user.email", "test@example.invalid")
    (remote / "value").write_text("first")
    git(remote, "add", "value")
    git(remote, "commit", "-qm", "first")
    first = git(remote, "rev-parse", "HEAD")
    (remote / "value").write_text("second")
    git(remote, "commit", "-qam", "second")
    tip = git(remote, "rev-parse", "HEAD")
    return remote, first, tip


def run_setup(
    base,  # temporary parent folder
    case,  # name of the Cocoa folder for this case
    package,  # folder name of the package
    prefix,  # prefix of the package's keys
    remote,  # Path of the local repository
    pin,  # commit hash to request
    deny_fetch,  # True makes every fetch fail
    expected,  # required status of the sourced script
):
    """Source the real setup script in a private Cocoa folder.

    The environment holds only what the script reads: the folder, the pin,
    the fake git and the message codes. Branch, tag, name, ignore and
    overwrite keys are removed so only the commit pin decides.

    Arguments:
      base, case       = the temporary folder and this case's subfolder.
      package, prefix  = "pyspk"/"PYSPK" or "fbre"/"FBRE".
      remote, pin      = the repository and the commit to check out.
      deny_fetch       = True to simulate a network failure on fetch.
      expected         = 55 (success) or 1 (failure).
    Returns:
      (the case's Cocoa folder, the CompletedProcess).
    Raises:
      AssertionError when the status differs from expected.
    """
    root = base / case
    (root / "external_modules/code").mkdir(parents=True, exist_ok=True)
    (root / "installation_scripts").mkdir(exist_ok=True)
    (root / "installation_scripts/flags_check.sh").write_text("return 0\n")
    wrapper = base / "git-wrapper"
    if not wrapper.exists():
        wrapper.write_text(GIT_WRAPPER)
        wrapper.chmod(0o755)
    env = dict(os.environ)
    for key in ("IGNORE_", "OVERWRITE_EXISTING_"):
        env.pop(key + prefix + "_CODE", None)
    for key in ("_GIT_BRANCH", "_GIT_TAG", "_NAME"):
        env.pop(prefix + key, None)
    env.update(
        {
            "ROOTDIR": str(root),
            "GIT": str(wrapper),
            prefix + "_URL": remote.as_uri(),
            prefix + "_GIT_COMMIT": pin,
            "PREFIX": prefix,
            "GIT_CLONE_MAXIMUM_DEPTH": "1",
            # two attempts and no wait between them: a refused fetch
            # fails in well under a second
            "GIT_NETWORK_MAX_ATTEMPTS": "2",
            "GIT_NETWORK_RETRY_DELAY": "0",
            "OUT1": str(root / "out"),
            "OUT2": str(root / "err"),
            "FETCH_LOG": str(root / "fetches"),
            "DENY_FETCH": "1" if deny_fetch else "0",
            "EC15": "GIT CLONE",
            "EC16": "GIT CHECKOUT",
        }
    )
    script = SCRIPTS / ("setup_" + package + ".sh")
    result = subprocess.run(
        ["bash", "-c", SOURCE_SCRIPT, "test", str(script)],
        env=env,
        capture_output=True,
        text=True,
    )
    assert expected == result.returncode, (
        f"{case}: setup_{package}.sh returned {result.returncode}, "
        f"expected {expected}. stderr: {result.stderr}"
    )
    return root, result


@pytest.mark.parametrize("package, prefix", PACKAGES)
def test_pinned_checkout_reruns(tmp_path, package, prefix):
    """Check clone, rerun, missing pin, changed pin and a broken folder.

    Steps:
      1. a first run clones the pinned tip without any fetch;
      2. a rerun on the existing checkout does not fetch either;
      3. a pin older than the shallow clone needs a fetch: refused, the
         script fails and names the fetch; allowed, it checks the pin out;
      4. changing the pin back to the tip works without a fetch;
      5. a package folder that is not a Git checkout fails with a message.

    Arguments:
      tmp_path        = pytest's temporary folder for this test.
      package, prefix = the package under test.
    Raises:
      AssertionError at the first step that misbehaves.
    """
    remote, first, tip = make_remote(base=tmp_path)
    checkout_of = {
        "local_tip": tmp_path / "local_tip/external_modules/code" / package,
        "missing_pin": tmp_path / "missing_pin/external_modules/code" / package,
    }

    # Steps 1 and 2: the tip is in the shallow clone, so no fetch is needed.
    for repeat in range(2):
        root, result = run_setup(
            base=tmp_path,
            case="local_tip",
            package=package,
            prefix=prefix,
            remote=remote,
            pin=tip,
            deny_fetch=True,
            expected=55,
        )
        assert not (root / "fetches").exists(), "a local pin must not fetch"
        # leave HEAD detached, as a user's earlier checkout may have done
        git(checkout_of["local_tip"], "checkout", "-q", "--detach", "HEAD")

    # Step 3: the first commit is missing from a depth-1 clone.
    root, result = run_setup(
        base=tmp_path,
        case="missing_pin",
        package=package,
        prefix=prefix,
        remote=remote,
        pin=first,
        deny_fetch=True,
        expected=1,
    )
    assert (prefix + " GIT FETCH") in result.stderr, result.stderr
    run_setup(
        base=tmp_path,
        case="missing_pin",
        package=package,
        prefix=prefix,
        remote=remote,
        pin=first,
        deny_fetch=False,
        expected=55,
    )
    assert first == git(checkout_of["missing_pin"], "rev-parse", "HEAD")

    # Step 4: back to the tip, which the fetch above already brought.
    run_setup(
        base=tmp_path,
        case="missing_pin",
        package=package,
        prefix=prefix,
        remote=remote,
        pin=tip,
        deny_fetch=True,
        expected=55,
    )
    assert tip == git(checkout_of["missing_pin"], "rev-parse", "HEAD")

    # Step 5: a plain folder where the checkout should be.
    broken = tmp_path / "bad_directory/external_modules/code" / package
    broken.mkdir(parents=True)
    root, result = run_setup(
        base=tmp_path,
        case="bad_directory",
        package=package,
        prefix=prefix,
        remote=remote,
        pin=tip,
        deny_fetch=True,
        expected=1,
    )
    assert "NOT A GIT CHECKOUT" in result.stderr, result.stderr
