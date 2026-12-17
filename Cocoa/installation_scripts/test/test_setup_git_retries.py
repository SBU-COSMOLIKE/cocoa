"""Check every setup script's own copy of the Git download helpers.

Each setup_<name>.sh that clones a repository carries its own copy of two
helpers: gitclone (clone into a temporary folder, retry, then move it into
place) and gitfetch (retry a fetch). The copies are repeated on purpose, so
each script reads on its own; the price is that an edit can miss a copy.
These tests run every copy, so a missed edit cannot hide.

The same scripts also repeat a "Resolve the requested revision" block that
turns <NAME>_GIT_COMMIT, _GIT_BRANCH or _GIT_TAG into a checkout. The second
test runs each copy of that block.

No package is installed and no network is used. A local repository with two
commits plays GitHub, and a git wrapper fails a chosen number of clone and
fetch calls before handing the rest to the real git found on PATH.

Run from the Cocoa folder:

    python -m pytest -p no:cacheprovider installation_scripts/test
"""
from pathlib import Path
import os
import re
import shutil
import subprocess


# This file sits in Cocoa/installation_scripts/test/.
SCRIPTS = Path(__file__).resolve().parents[1]

# The real git: the wrapper and the revision blocks call it by full path, so
# the wrapper named "git" never calls itself.
REAL_GIT = shutil.which("git")

# A git that fails the first FAIL_COUNT clone/fetch calls (status 42), as a
# dropped network connection would. A failed clone leaves its target folder
# behind, as an interrupted recursive clone can.
FAILING_GIT = """#!/bin/bash
if [ clone = "$1" ] || [ fetch = "$1" ]; then
  count=0
  if [ -f "$COUNTER" ]; then read count < "$COUNTER"; fi
  count=$((count + 1))
  echo "$count" > "$COUNTER"
  if [ "$count" -le "$FAIL_COUNT" ]; then
    if [ clone = "$1" ]; then mkdir -p "${@: -1}"; fi
    exit 42
  fi
fi
exec "$REAL_GIT" "$@"
"""

# Shell stand-ins for the helpers a revision block calls. gitfetch must not
# run: a pin that is already in the checkout needs no network.
REVISION_HELPERS = """cdfolder() { cd "$1"; }
error() { echo "$*" >&2; }
gitfetch() { echo UNEXPECTED_FETCH >&2; return 1; }
"""

# The setup scripts whose revision blocks live in a different folder
# variable; the test points that variable at the test repository.
OTHER_FOLDER_KEYS = {
    "MGCAMB": "${ECODEF:?}/${TFOLDER:?}",
    "COBAYA": "${COB:?}",
}


def run_bash(
    command,  # bash source to run
    env,  # environment of the shell
):
    """Run bash source in a fresh shell and capture its output.

    Arguments:
      command = the bash text, passed to bash -c.
      env     = the environment dictionary.
    Returns:
      the CompletedProcess (returncode, stdout, stderr).
    """
    return subprocess.run(
        ["bash", "-c", command],
        env=env,
        capture_output=True,
        text=True,
    )


def make_repository(
    folder,  # folder to create the repository in
):
    """Create a repository with two commits, "first" and "second".

    Arguments:
      folder = Path of the new repository.
    Returns:
      the hash of the first commit.
    """
    subprocess.run([REAL_GIT, "init", "-q", str(folder)], check=True)
    for key, value in (("user.name", "Test"), ("user.email", "test@example.invalid")):
        subprocess.run(
            [REAL_GIT, "-C", str(folder), "config", key, value],
            check=True,
        )
    for value in ("first", "second"):
        (folder / "value").write_text(value)
        subprocess.run([REAL_GIT, "-C", str(folder), "add", "value"], check=True)
        subprocess.run(
            [REAL_GIT, "-C", str(folder), "commit", "-qm", value],
            check=True,
        )
    first = subprocess.check_output(
        [REAL_GIT, "-C", str(folder), "rev-parse", "HEAD~1"],
        text=True,
    )
    return first.strip()


def scripts_with_gitclone():
    """List the setup scripts that define their own gitclone helper.

    Returns:
      a sorted list of Paths.
    """
    found = []
    for script in sorted(SCRIPTS.glob("setup_*.sh")):
        if "gitclone()" in script.read_text():
            found.append(script)
    return found


def count(
    counter,  # file the wrapper writes its call count to
):
    """Read how many clone/fetch calls the wrapper has seen."""
    return int(counter.read_text().strip())


def test_every_gitclone_copy_retries_and_cleans_up(tmp_path):
    """Run each script's gitclone and gitfetch against a failing git.

    For each copy:
      1. two failed clones then a third that works: success, three calls,
         and no temporary clone folder left behind;
      2. a fetch in that checkout, failing twice: success after three calls;
      3. a clone that always fails: stops at the attempt limit (3) and
         leaves neither the target nor a temporary folder;
      4. a clone onto an existing checkout fails and never deletes it.

    Arguments:
      tmp_path = pytest's temporary folder for this test.
    Raises:
      AssertionError naming the script whose copy misbehaves.
    """
    remote = tmp_path / "remote"
    remote.mkdir()
    make_repository(folder=remote)
    wrapper_folder = tmp_path / "bin"
    wrapper_folder.mkdir()
    wrapper = wrapper_folder / "git"
    wrapper.write_text(FAILING_GIT)
    wrapper.chmod(0o755)
    counter = tmp_path / "count"
    scripts = scripts_with_gitclone()
    assert 30 <= len(scripts), f"expected 30+ setup scripts, found {len(scripts)}"
    for script in scripts:
        text = script.read_text()
        # the helpers sit between gitfetch() and the cleanup functions
        helpers = text[text.index("gitfetch()"):text.index("unset_env_vars () {")]
        env = dict(os.environ)
        env.update(
            {
                "GIT": str(wrapper),
                "REAL_GIT": REAL_GIT,
                "COUNTER": str(counter),
                "FAIL_COUNT": "2",
                "GIT_NETWORK_MAX_ATTEMPTS": "3",
                "GIT_NETWORK_RETRY_DELAY": "0",
                "REMOTE": remote.as_uri(),
                "DEST": str(tmp_path / "checkout"),
            }
        )
        clone = helpers + '\ngitclone "$DEST" "$REMOTE" --depth 1'

        # 1. two failures, then a clean clone
        result = run_bash(command=clone, env=env)
        assert 0 == result.returncode, (script.name, result.stderr)
        assert 3 == count(counter=counter), script.name
        assert [] == list(tmp_path.glob("checkout.clone.*")), script.name

        # 2. a fetch that fails twice, then succeeds
        counter.unlink()
        result = run_bash(command=helpers + '\ncd "$DEST"\ngitfetch', env=env)
        assert 0 == result.returncode, (script.name, result.stderr)
        assert 3 == count(counter=counter), script.name

        # 3. a clone that never succeeds stops at the limit, leaving nothing
        counter.unlink()
        env["FAIL_COUNT"] = "10"
        env["DEST"] = str(tmp_path / "failed")
        result = run_bash(command=clone, env=env)
        assert 1 == result.returncode, (script.name, result.stderr)
        assert 3 == count(counter=counter), script.name
        assert not (tmp_path / "failed").exists(), script.name
        assert [] == list(tmp_path.glob("failed.clone.*")), script.name

        # 4. an existing checkout is never removed by a failing clone
        env["DEST"] = str(tmp_path / "checkout")
        result = run_bash(command=clone, env=env)
        assert 1 == result.returncode, script.name
        assert "second" == (tmp_path / "checkout/value").read_text(), script.name
        shutil.rmtree(tmp_path / "checkout")
        counter.unlink()


def test_every_revision_block_prefers_commit_and_repeats_tags(tmp_path):
    """Run each copy of the "Resolve the requested revision" block.

    Each block is run in a repository that already holds both commits:
      1. with a commit key and a branch key both set, the commit wins
         (the branch does not even exist) and no fetch happens;
      2. with only a tag set, two runs in a row both succeed, so a repeated
         tag checkout does not trip over the temporary branch it creates.

    Arguments:
      tmp_path = pytest's temporary folder for this test.
    Raises:
      AssertionError naming the script whose block misbehaves.
    """
    repository = tmp_path / "package"
    first = make_repository(folder=repository)
    subprocess.run(
        [REAL_GIT, "-C", str(repository), "tag", "test-tag", first],
        check=True,
    )
    blocks = 0
    for script in scripts_with_gitclone():
        text = script.read_text()
        pattern = r"# Resolve the requested revision[\s\S]*?\n  fi\nfi\n"
        for match in re.finditer(pattern, text):
            block = match.group(0)
            prefix = re.search(r"\$\{(\w+)_GIT_COMMIT", block).group(1)
            if prefix in OTHER_FOLDER_KEYS:
                block = block.replace(OTHER_FOLDER_KEYS[prefix], "${PACKDIR:?}")
            env = dict(os.environ)
            env.update(
                {
                    "GIT": REAL_GIT,
                    "PACKDIR": str(repository),
                    "OUT1": "/dev/null",
                    "OUT2": "/dev/null",
                    "EC16": "CHECKOUT",
                    prefix + "_GIT_COMMIT": first,
                    prefix + "_GIT_BRANCH": "missing-branch",
                    prefix + "_GIT_TAG": "",
                }
            )

            # 1. the commit wins over a branch that does not exist
            result = run_bash(command=REVISION_HELPERS + block, env=env)
            assert 0 == result.returncode, (script.name, result.stderr)
            assert "first" == (repository / "value").read_text(), script.name

            # 2. the same tag twice in a row
            env[prefix + "_GIT_COMMIT"] = ""
            env[prefix + "_GIT_BRANCH"] = ""
            env[prefix + "_GIT_TAG"] = "test-tag"
            for repeat in range(2):
                result = run_bash(command=REVISION_HELPERS + block, env=env)
                assert 0 == result.returncode, (script.name, result.stderr)
            blocks += 1
    assert 30 <= blocks, f"expected 30+ revision blocks, found {blocks}"
