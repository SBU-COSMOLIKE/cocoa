"""Check that start and stop keep the links that shared users rely on.

Cocoa links its packages and projects into Cobaya's folders
(installation_scripts/managed_links.py). Several terminals and jobs can use one
checkout, so start must never remove a link that another program reads, and
only a plain stop typed by the user may remove links. These tests check that
contract with the real scripts: each builds a small temporary checkout, sources
start_cocoa.sh and stop_cocoa.sh in a fresh bash process, and then inspects the
links, the files and the shell variables that remain. No function is replaced
at run time, and nothing outside the temporary folder changes.

Terms used below:
- A checkout is a temporary Cocoa folder with the real start, stop, setup and
  compile scripts, a venv in .local and one project, sample_survey.
- An interactive session runs bash -i, the case of a user typing at a prompt.
- Plain stop is `source ./stop_cocoa.sh` without an argument.
- In the bash scripts, [[ -z ${ROOTDIR+x} ]] is true only when ROOTDIR is
  unset: ${ROOTDIR+x} expands to x for any set variable, even an empty one.
- Each script ends its lines with "|| exit N" or "&& exit N", so a failing test
  shows the number of the bash line that went wrong.

Run from the Cocoa folder:

    python -m pytest -p no:cacheprovider installation_scripts/test/test_preserve_links.py
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest


# The tests copy the entry points and helpers into a temporary directory.
# No start or stop is sourced against the actual installation.
COCOA = Path(__file__).resolve().parents[2]
SCRIPTS = COCOA / "installation_scripts"
PROJECT = "sample_survey"


def checkout(directory):
    """Build a temporary checkout that start_cocoa.sh and stop_cocoa.sh can use.

    Copies the five top-level scripts and every .py and .sh file of
    installation_scripts, creates the four folders that receive links, and adds
    the project sample_survey. Its interface, likelihood, data and theory folders
    each hold sample.txt, so a test can read through every link. Its
    chains/active.txt shows that stop never touches a project's results. An
    empty PyFAST-PT folder stands for one installed package. Keep BiHalofit
    enabled to check its link even before the core is installed. A venv
    without pip is sufficient for these tests.

    Arguments:
      directory = path of a folder that does not exist yet

    Returns:
      the checkout's absolute path, a pathlib.Path.
    """
    directory.mkdir()
    root = directory.resolve()
    for file in (
        "start_cocoa.sh",
        "stop_cocoa.sh",
        "set_installation_options.sh",
        "setup_cocoa.sh",
        "compile_cocoa.sh",
    ):
        shutil.copyfile(src=COCOA / file, dst=root / file)
    folder = root / "installation_scripts"
    folder.mkdir()
    for file in SCRIPTS.iterdir():
        if file.is_file() and file.suffix in (".py", ".sh"):
            shutil.copyfile(src=file, dst=folder / file.name)
    for relative in (
        "external_modules/code",
        "external_modules/data",
        "cobaya/cobaya/likelihoods",
        "cobaya/cobaya/theories",
    ):
        (root / relative).mkdir(parents=True)
    for name in (
        "interface",
        "likelihood",
        "data",
        "theory",
    ):
        target = root / "projects" / PROJECT / name
        target.mkdir(parents=True)
        (target / "sample.txt").write_text("readable")
    (root / "projects" / PROJECT / "chains").mkdir()
    (root / "projects" / PROJECT / "chains/active.txt").write_text("untouched")
    (root / "external_modules/code/PyFAST-PT").mkdir()
    subprocess.run(
        args=[
            sys.executable,
            "-B",
            "-m",
            "venv",
            "--without-pip",
            str(root / ".local"),
        ],
        check=True,
        timeout=30,
    )
    return root


@pytest.fixture
def root(tmp_path):
    """Give each test its own fresh checkout in pytest's temporary folder.

    Arguments:
      tmp_path = temporary parent of the independent checkouts.

    Returns:
      The absolute path of the disposable checkout.
    """
    return checkout(directory=tmp_path / "cocoa")


def paths(root):
    """List the five links that most tests check, in a fixed order.

    The four project links (code, data, likelihood, theory) come first, then the
    FAST-PT theory link, so a test can unpack them as code, data, like, theory,
    fastpt.

    Arguments:
      root = the checkout's path

    Returns:
      a list of five pathlib.Path objects.
    """
    return [
        root / "external_modules/code" / PROJECT,
        root / "external_modules/data" / PROJECT,
        root / "cobaya/cobaya/likelihoods" / PROJECT,
        root / "cobaya/cobaya/theories" / PROJECT,
        root / "cobaya/cobaya/theories/fastpt",
    ]


def command(
    script,  # Bash commands for the new shell
    interactive=False,  # whether to run Bash as an interactive shell
):
    """Return the argument list that runs script in a clean bash.

    --noprofile and --norc keep the user's startup files out; -i makes the
    shell interactive, as when a user types at a prompt.

    Arguments:
      script      = bash commands, one per line
      interactive = True to run bash -i

    Returns:
      the argument list for subprocess.
    """
    return [
        "/bin/bash",
        "--noprofile",
        "--norc",
        "-ic" if interactive else "-c",
        script,
    ]


def environment(
    root,  # temporary CoCoA checkout
    overrides=None,  # extra environment values for this session
):
    """Return a small, fixed environment for one session.

    Only PATH comes from the test runner. HOME points into the checkout, so no
    user file is read, and CONDA_PREFIX points to the Python that runs the
    tests. PYTHONDONTWRITEBYTECODE=1 keeps .pyc files out of the checkout.

    Arguments:
      root   = the checkout's path
      overrides = extra variables, for example SLURM_JOB_ID="421"

    Returns:
      a dict of environment variables.
    """
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(root),
        "CONDA_PREFIX": sys.base_prefix,
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if overrides is not None:
        env.update(overrides)
    return env


def session(
    root,  # temporary CoCoA checkout
    script,  # Bash commands for the new shell
    interactive=False,  # whether to run Bash as an interactive shell
    overrides=None,  # extra environment values for this session
):
    """Run script in the checkout and fail the test if bash exits with an error.

    Arguments:
      root        = the checkout's path
      script      = bash commands, run from the checkout
      interactive = True to run bash -i
      overrides   = extra environment variables

    Returns:
      the subprocess.CompletedProcess, whose stdout and stderr a test may read.

    Raises:
      AssertionError with bash's output when bash exits with a nonzero status.
    """
    run = subprocess.run(
        args=command(script=script, interactive=interactive),
        cwd=root,
        env=environment(root=root, overrides=overrides),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert 0 == run.returncode, run.stdout + run.stderr
    return run


def test_keep_links_and_restore_environment(root):
    """--preserve-links keeps every link and restores the shell completely.

    Fails if stop removes a link that other users may still read, if it leaves
    ROOTDIR, VIRTUAL_ENV or an LD_LIBRARY_PATH that did not exist before start,
    or if it touches a project's chains.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(
        root=root,
        script="""
unset LD_LIBRARY_PATH
source ./start_cocoa.sh || exit 1
source ./stop_cocoa.sh --preserve-links || exit 2
[[ -z ${ROOTDIR+x} && -z ${LD_LIBRARY_PATH+x} && -z ${VIRTUAL_ENV+x} ]] || exit 3
""",
        interactive=True,
    )
    assert all(link.is_symlink() for link in paths(root=root))
    marker = root / "projects" / PROJECT / "chains/active.txt"
    assert "untouched" == marker.read_text()


def test_manual_stop_removes_only_owned_links(root):
    """A plain stop typed by the user removes only the links that Cocoa made.

    The project folder is renamed, one link is replaced by a real file and one
    by a link to the user's own folder. Fails if stop deletes the file or the
    foreign link, if it keeps a link that Cocoa made, or if it touches chains.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(root=root, script="source ./start_cocoa.sh")
    foreign = root / "personal"
    foreign.mkdir()
    # Doubled braces pass shell substitutions through the Python f-string.
    script = f"""
source ./start_cocoa.sh || exit 1
mv projects/{PROJECT} projects/renamed || exit 2
rm external_modules/code/{PROJECT} external_modules/data/{PROJECT}
echo keep > external_modules/code/{PROJECT}
ln -s "$PWD/personal" external_modules/data/{PROJECT}
source ./stop_cocoa.sh || exit 3
[[ -z ${{ROOTDIR+x}} ]] || exit 4
"""
    session(
        root=root,
        script=script,
        interactive=True,
    )
    (
        code,
        data,
        like,
        theory,
        fastpt,
    ) = paths(root=root)
    assert "keep\n" == code.read_text()
    assert data.is_symlink() and data.resolve() == foreign
    assert not any(os.path.lexists(link) for link in (like, theory, fastpt))
    assert "untouched" == (root / "projects/renamed/chains/active.txt").read_text()


@pytest.mark.parametrize("interactive,slurm,nested", [
    (False, "", False), (True, "421", False), (True, "", True),
])
def test_indirect_stop_keeps_links(
    root,  # temporary CoCoA checkout
    interactive,  # whether to run Bash as an interactive shell
    slurm,  # Slurm job ID, or an empty string outside a job
    nested,  # whether a script sources stop on behalf of the user
):
    """A plain stop that the user did not type keeps the links.

    Three cases: a non-interactive script, an interactive shell inside a Slurm
    job (SLURM_JOB_ID set), and a stop sourced from another script. Fails if any
    of them removes a link, or leaves the shell active.

    Arguments:
      interactive = True to run bash -i
      slurm       = value of SLURM_JOB_ID, empty for no job
      nested      = True to source stop from a second script
    """
    script = "source ./stop_cocoa.sh"
    if nested:
        (root / "nested.sh").write_text(script + "\n")
        script = "source ./nested.sh"
    session(
        root=root,
        script="source ./start_cocoa.sh || exit 1\n" + script +
            "\n[[ -z ${ROOTDIR+x} ]] || exit 2",
        interactive=interactive,
        overrides={"SLURM_JOB_ID": slurm},
    )
    assert all(link.is_symlink() for link in paths(root=root))


def test_wrong_option_never_deletes_links(root):
    """A mistyped option (--preserve-link) keeps every link and returns failure.

    Fails if the typo counts as a plain stop and removes links, or if stop
    reports success for it.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    run = session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
source ./stop_cocoa.sh --preserve-link && exit 2
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} && -z ${COCOA_STOP_FAILED+x} ]] || exit 3
""",
        interactive=True,
    )
    assert "Usage:" in run.stderr
    assert all(link.is_symlink() for link in paths(root=root))


def test_switch_and_wrong_checkout(
    root,  # temporary CoCoA checkout
    tmp_path,  # pytest directory for independent checkouts
):
    """A plain stop typed in another checkout changes no link of either checkout.

    The terminal is active in the first checkout and moves to the second. Fails
    if that stop removes links of either checkout or changes the working folder,
    or if starting the second checkout afterwards activates the first.

    Arguments:
      root = temporary checkout created by the root fixture.
      tmp_path = temporary parent of the independent checkouts.
    """
    other = checkout(directory=tmp_path / "other")
    session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
cd "$OTHER" || exit 2
source ./stop_cocoa.sh || exit 3
[[ "$PWD" -ef "$OTHER" && -z ${ROOTDIR+x} ]] || exit 4
cd "$FIRST" && source ./start_cocoa.sh || exit 5
cd "$OTHER" && source ./start_cocoa.sh || exit 6
[[ "$ROOTDIR" -ef "$OTHER" && "$PWD" -ef "$OTHER" ]] || exit 7
[[ "$VIRTUAL_ENV" -ef "$OTHER/.local" ]] || exit 8
source ./stop_cocoa.sh --preserve-links || exit 8
""",
        interactive=True,
        overrides={"FIRST": str(root), "OTHER": str(other)},
    )
    for location in (root, other):
        assert all(link.is_symlink() for link in paths(root=location))


def test_conflict_and_failure_preserve_the_other_links(root):
    """A start that finds an occupied link path fails and changes nothing else.

    One project link is replaced by a link to another folder. Fails if start
    succeeds anyway, leaves the shell active, rewrites or writes through the
    foreign link, or removes the other links.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(root=root, script="source ./start_cocoa.sh")
    links = paths(root=root)
    links[2].unlink()
    links[2].symlink_to(root / "projects")
    session(
        root=root,
        script="""
source ./start_cocoa.sh && exit 1
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 2
""",
    )
    assert links[2].resolve() == root / "projects"
    assert all(link.is_symlink() for link in links)
    assert not (root / "projects/likelihood").exists()


def test_concurrent_starts_leave_a_live_reader_undisturbed(root):
    """Ten sessions start and stop at once while this test reads every link.

    Each session starts twice and stops with --preserve-links, with an inherited
    -d argument as a parent script would pass it. Meanwhile the test reads the
    project files through the links and compares the links' inode numbers, which
    change when a link is removed and made again. Fails if a read fails, if a
    link is replaced even once, if a session fails, or if start rewrites a
    projects/.gitignore that the user wrote.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    ignore = root / "projects/.gitignore"
    ignore.write_text("user rule\n")
    session(root=root, script="source ./start_cocoa.sh")
    links = paths(root=root)
    # A successful read alone cannot rule out a fast unlink and recreate.
    # lstat reads the link's inode even if its target has disappeared.
    original = [link.lstat().st_ino for link in links]
    run = command(script="""
set -- -d
source ./start_cocoa.sh || exit 1
source ./start_cocoa.sh || exit 2
source ./stop_cocoa.sh --preserve-links || exit 3
""")
    children = []
    for _ in range(10):
        child = subprocess.Popen(
            args=run,
            cwd=root,
            env=environment(root=root),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        children.append(child)
    checks = 0
    deadline = time.monotonic() + 30
    try:
        # poll() returns None until the child exits. Keep reading paths
        # throughout the overlap and bound a failure with the deadline.
        while any(child.poll() is None for child in children):
            assert time.monotonic() < deadline
            for link in links[:4]:
                assert "readable" == (link / "sample.txt").read_text()
            assert original == [link.lstat().st_ino for link in links]
            checks += 1
            time.sleep(0.005)
        for child in children:
            assert 0 == child.wait()
        assert 0 < checks
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait()
    assert "user rule\n" == ignore.read_text()


@pytest.mark.parametrize("runner", ["setup", "compile"])
def test_internal_stop_on_runner_error(
    root,  # temporary CoCoA checkout
    runner,  # setup, start or compile entry point under test
):
    """A runner given an invalid option stops early and keeps every link.

    setup_cocoa.sh and compile_cocoa.sh deactivate through an internal stop on
    this error, before any download or build. Fails if that stop removes or
    remakes a link, or if the shell stays active.

    Arguments:
      runner = "setup" or "compile"
    """
    session(root=root, script="source ./start_cocoa.sh")
    original = [p.lstat().st_ino for p in paths(root=root)]
    session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
source "./${RUNNER}_cocoa.sh" --invalid-option && exit 2
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 3
""",
        interactive=True,
        overrides={"RUNNER": runner},
    )
    assert original == [p.lstat().st_ino for p in paths(root=root)]


def test_restart_adds_only_the_new_package(root):
    """A second start with bfmt enabled adds its link and leaves the others alone.

    bfmt is disabled at the first start; a second options file enables it under
    another folder name. Fails if the second start misses the new link, points
    it to the wrong folder or replaces any existing link.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("export IGNORE_BFMT_CODE=1\n")
    session(root=root, script="source ./start_cocoa.sh")
    original = [p.lstat().st_ino for p in paths(root=root)]
    new = root / "external_modules/code/new_bfmt_local"
    new.mkdir()
    (root / "second.sh").write_text(
        'source ./set_installation_options.sh || return 1\n'
        'unset IGNORE_BFMT_CODE\nexport BFMT_NAME=new_bfmt_local\n'
    )
    session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
export SET_INSTALLATION_OPTIONS="$PWD/second.sh"
source ./start_cocoa.sh || exit 2
[[ -z ${IGNORE_BFMT_CODE:-} && -L cobaya/cobaya/theories/bfmt ]] || exit 3
source ./stop_cocoa.sh --preserve-links || exit 4
""",
    )
    assert original == [p.lstat().st_ino for p in paths(root=root)]
    assert (root / "cobaya/cobaya/theories/bfmt").resolve() == new


def test_package_installed_after_start(root):
    """A package installed after start is usable without a second start.

    Start links FAST-PT before its folder exists. Fails if start skips the link
    of a package that is not installed yet, which breaks the single-package
    workflow of the installation guide.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    (root / "external_modules/code/PyFAST-PT").rmdir()
    session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
mkdir external_modules/code/PyFAST-PT || exit 2
[[ cobaya/cobaya/theories/fastpt -ef external_modules/code/PyFAST-PT ]] || exit 3
""",
    )


def test_changed_emulator_folder_can_be_cleaned_from_an_idle_shell(root):
    """After EMULTRF_NAME changes, plain stop in an inactive shell repairs links.

    The second start fails on the old emulmps link, so the shell is not active.
    Fails if plain stop then keeps the old link, or if the next start does not
    link the new folder.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(root=root, script="source ./start_cocoa.sh")
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("export EMULTRF_NAME=second\n")
    session(
        root=root,
        script="""
source ./start_cocoa.sh && exit 1
[[ -L cobaya/cobaya/theories/emulmps ]] || exit 2
source ./stop_cocoa.sh || exit 3
[[ ! -L cobaya/cobaya/theories/emulmps ]] || exit 4
source ./start_cocoa.sh || exit 5
expected="$PWD/external_modules/code/emulators/second/emulmps"
[[ $(readlink cobaya/cobaya/theories/emulmps) == "$expected" ]]
""",
        interactive=True,
    )


def test_data_on_another_disk(
    root,  # temporary CoCoA checkout
    tmp_path,  # pytest directory for independent checkouts
):
    """external_modules/data may be a link to another disk.

    Fails if start refuses the linked data folder, if stop leaves the project's
    data link, or if stop removes the data folder's own link or a user file in
    it.

    Arguments:
      tmp_path = pytest's temporary folder, where the "other disk" is made
    """
    data = root / "external_modules/data"
    disk = tmp_path / "external"
    data.rename(disk)
    data.symlink_to(disk, target_is_directory=True)
    (disk / "personal").write_text("keep")
    session(root=root, script="source ./start_cocoa.sh")
    assert "readable" == (disk / PROJECT / "sample.txt").read_text()
    session(
        root=root,
        script="source ./stop_cocoa.sh",
        interactive=True,
    )
    assert not (disk / PROJECT).is_symlink()
    assert data.is_symlink()
    assert "keep" == (disk / "personal").read_text()


def test_failed_cleanup_still_deactivates(root):
    """A plain stop whose link cleanup fails still restores the shell.

    The link helper is hidden, so the cleanup cannot run. Fails if stop returns
    success, or leaves ROOTDIR or VIRTUAL_ENV set.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
mv installation_scripts/managed_links.py installation_scripts/hidden.py || exit 2
source ./stop_cocoa.sh && exit 3
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 4
""",
        interactive=True,
    )


def test_inherited_arguments_do_not_block_deactivation(root):
    """An argument inherited from a calling script keeps the links and deactivates.

    bash passes the caller's positional arguments to a sourced file that gets
    none of its own. Fails if stop takes --some-parent-option as its own option
    and refuses to deactivate, or if it removes links.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    run = session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
set -- --some-parent-option
source ./stop_cocoa.sh || exit 2
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 3
""",
    )
    assert "Usage:" not in run.stderr
    assert all(path.is_symlink() for path in paths(root=root))


def test_preserve_from_subdirectory_and_foreign_file(root):
    """Stop keeps the working folder, and start never overwrites a user's file.

    Stop runs from projects/ as ../stop_cocoa.sh; then a project link is
    replaced by a real file. Fails if stop changes the working folder, or if
    the next start overwrites or deletes the user's file.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
cd projects || exit 2
source ../stop_cocoa.sh --preserve-links || exit 3
[[ "$PWD" -ef "$EXPECTED" && -z ${ROOTDIR+x} ]] || exit 4
""",
        overrides={"EXPECTED": str(root / "projects")},
    )
    like = paths(root=root)[2]
    like.unlink()
    like.write_text("private")
    session(root=root, script="source ./start_cocoa.sh && exit 1\nexit 0")
    assert "private" == like.read_text()


def test_cleanup_relinks_a_waiting_job(root):
    """After a deliberate cleanup, the next start makes every link again.

    This is the repair for a queued job that starts after a plain stop removed
    the links: run start once more. Fails if start leaves a link missing or
    broken.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(
        root=root,
        script="source ./start_cocoa.sh && source ./stop_cocoa.sh",
        interactive=True,
    )
    assert all(not os.path.lexists(p) for p in paths(root=root))
    session(root=root, script="source ./start_cocoa.sh")
    assert all(p.is_symlink() and p.exists() for p in paths(root=root))


def test_project_added_after_first_start(root):
    """A project added after the first start gets its links and one ignore line.

    Fails if start skips the new project, writes its name twice, or loses a line
    that the user added to projects/.gitignore.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    session(root=root, script="source ./start_cocoa.sh")
    ignore = root / "projects/.gitignore"
    with ignore.open("a") as out:
        out.write("personal\n")
    (root / "projects/later/data").mkdir(parents=True)
    session(
        root=root,
        script="source ./start_cocoa.sh && source ./start_cocoa.sh",
    )
    link = root / "external_modules/data/later"
    assert link.resolve() == root / "projects/later/data"
    assert ignore.read_text().splitlines() == [
        PROJECT,
        ".gitignore",
        "personal",
        "later",
    ]


@pytest.mark.parametrize("key,subpath", [
    ("BFMT_NAME", "cobaya/cobaya/theories/bfmt"),
    ("FASTPT_WRAPPER_NAME", "cobaya/cobaya/theories/fastpt"),
    ("COSMOLIKE_NAME", "cobaya/cobaya/theories/bacco_bispectrum"),
    ("EMULTRF_NAME", "cobaya/cobaya/theories/emulmps"),
    ("ACTDR6_CMBONLY_NAME", "cobaya/cobaya/likelihoods/act_dr6_cmbonly"),
    ("ACTDR6_MFLIKE_NAME", "cobaya/cobaya/likelihoods/act_dr6_mflike"),
    ("SO_MFLIKE_NAME", "cobaya/cobaya/theories/mflike"),
    ("PL2020_HILLIPOP_NAME", "cobaya/cobaya/likelihoods/planck_2020_hillipop"),
    ("PL2020_LOLLIPOP_NAME", "cobaya/cobaya/likelihoods/planck_2020_lollipop"),
    ("COSMOPOWER_SOLIKET_NAME", "cobaya/cobaya/theories/cosmopower"),
])
def test_cleanup_after_package_name_reverts(
    root,  # temporary CoCoA checkout
    key,  # package folder option in set_installation_options.sh
    subpath,  # managed link relative to the checkout
):
    """After a NAME key changes back to its default, plain stop repairs links.

    The first start uses previous_name for one package; the next start uses the
    default and fails on the old link. Fails if that start succeeds or leaves
    the shell active, if plain stop keeps the old link, or if the next start
    does not use the default folder.

    Arguments:
      key     = the NAME key that changes, for example "BFMT_NAME"
      subpath = the link that the key controls, relative to the checkout
    """
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("unset IGNORE_COSMOPOWER_CODE IGNORE_LIPOP_LIKELIHOOD_CODE\n")
    (root / "custom.sh").write_text(
        f"source ./set_installation_options.sh || return 1\nexport {key}=previous_name\n"
    )
    session(
        root=root,
        script="""
export SET_INSTALLATION_OPTIONS="$PWD/custom.sh"
source ./start_cocoa.sh || exit 1
[[ "$(readlink "$LINK")" == *previous_name* ]] || exit 2
if [[ $KEY == COSMOLIKE_NAME ]]; then
  for name in cfastpt cosmolike log.c; do
    [[ $(readlink "external_modules/code/$name") == *previous_name* ]] || exit 9
  done
  [[ $(readlink cobaya/cobaya/theories/bihalofit) == *previous_name* ]] || exit 10
fi
source ./start_cocoa.sh && exit 3
[[ -L "$LINK" && -z ${ROOTDIR+x} ]] || exit 4
source ./stop_cocoa.sh || exit 5
[[ ! -L "$LINK" ]] || exit 6
if [[ $KEY == COSMOLIKE_NAME ]]; then
  for name in cfastpt cosmolike log.c; do
    [[ ! -L "external_modules/code/$name" ]] || exit 11
  done
  [[ ! -L cobaya/cobaya/theories/bihalofit ]] || exit 12
fi
source ./start_cocoa.sh || exit 7
[[ -L "$LINK" && "$(readlink "$LINK")" != *previous_name* ]] || exit 8
""",
        interactive=True,
        overrides={"LINK": subpath, "KEY": key},
    )


def test_read_only_ignore_file_cannot_block_activation(root):
    """A read-only projects/.gitignore prints a warning but never blocks start.

    Fails if start stops on the failed write, prints no warning naming the file,
    changes the file, or leaves a project link missing. The test is skipped for
    an account that can write to read-only files, such as root.

    Arguments:
      root = temporary checkout created by the root fixture.
    """
    path = root / "projects/.gitignore"
    path.write_text("unchanged\n.gitignore\n")
    path.chmod(0o444)
    if os.access(path, os.W_OK):
        pytest.skip("This account can write to a read-only file")
    run = session(root=root, script="source ./start_cocoa.sh")
    assert "could not update" in run.stderr and str(path) in run.stderr
    assert "unchanged\n.gitignore\n" == path.read_text()
    assert all(p.is_symlink() for p in paths(root=root))


def test_clean_stop_and_project_helpers_are_quiet(root):
    """Separate project cleanup from an explicit stop of the checkout.

    A project-only scan used to report live theory links as foreign. Check the
    diagnostic as well as the links, because the command can succeed while
    printing a false alarm.

    Arguments:
      root = temporary CoCoA checkout.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    run = session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
source ./installation_scripts/delete_link_all_projects.sh || exit 2
[[ ! -L cobaya/cobaya/likelihoods/sample_survey ]] || exit 3
[[ -L cobaya/cobaya/theories/bacco_bispectrum ]] || exit 4
[[ -L cobaya/cobaya/theories/bihalofit ]] || exit 5
source ./installation_scripts/create_link_all_projects.sh || exit 6
[[ -L cobaya/cobaya/likelihoods/sample_survey ]] || exit 7
source ./stop_cocoa.sh || exit 8
[[ ! -L cobaya/cobaya/theories/bacco_bispectrum ]] || exit 9
[[ ! -L cobaya/cobaya/theories/bihalofit ]] || exit 10
""",
        interactive=True,
    )
    assert "unrecognized links" not in run.stderr
    assert "Kept " not in run.stderr


@pytest.mark.parametrize("caller", [
    "helper() { source ./stop_cocoa.sh; }; helper",
    "( source ./stop_cocoa.sh )",
    "SLURM_JOBID=123 source ./stop_cocoa.sh",
])
def test_interactive_indirect_call(
    root,  # temporary CoCoA checkout
    caller,  # indirect Bash invocation of the stop script
):
    """Keep the links when an interactive helper sources stop.

    In Bash 3.2 the source stack alone cannot distinguish a shell function from a
    command typed at the prompt. A script must never gain cleanup privileges
    through a short stack.

    Arguments:
      root = temporary CoCoA checkout.
      caller = indirect Bash invocation of the stop script.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    session(
        root=root,
        script="source ./start_cocoa.sh || exit 1\n" + caller,
        interactive=True,
    )
    assert all(p.is_symlink() for p in paths(root=root))


@pytest.mark.parametrize("runner", ["start", "setup"])
def test_missing_options_restores_saved_variables(
    root,  # temporary CoCoA checkout
    runner,  # setup, start or compile entry point under test
):
    """Discard the saved shell state on an early options failure.

    The runner saves PATH and the compiler settings before ROOTDIR exists. Failure
    to read the options must undo those saves without trying to clean another
    checkout.

    Arguments:
      root = temporary CoCoA checkout.
      runner = setup, start or compile entry point under test.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    session(
        root=root,
        script="""
before=$PATH
export SET_INSTALLATION_OPTIONS="$PWD/absent"
source "./${RUNNER}_cocoa.sh" && exit 1
[[ "$PATH" == "$before" && -z ${ROOTDIR+x} ]] || exit 2
[[ -z ${SET_INSTALLATION_OPTIONS+x} ]] || exit 4
[[ -z $(compgen -v OLD_) ]] || exit 3
""",
        overrides={"RUNNER": runner},
    )


def test_unknown_axion_link_is_preserved(root):
    """Keep a custom axion link when the identifying option has been cleared.

    A same-name theory link may belong to a user. Cleanup requires the matching
    package option in the active environment.

    Arguments:
      root = temporary CoCoA checkout.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("\nexport INSTALL_AXIE_CAMB_V2=1 AXION_HMCODE_NAME=custom_axion\n")
    run = session(
        root=root,
        script="""
source ./start_cocoa.sh || exit 1
source ./stop_cocoa.sh --preserve-links || exit 2
source ./stop_cocoa.sh || exit 3
[[ -L cobaya/cobaya/theories/custom_axion ]] || exit 4
source ./start_cocoa.sh || exit 5
source ./stop_cocoa.sh || exit 6
[[ ! -L cobaya/cobaya/theories/custom_axion ]] || exit 7
""",
        interactive=True,
    )
    assert "custom_axion" in run.stderr


@pytest.mark.parametrize("invalid", ["..", "other/folder"])
def test_invalid_folder_name(
    root,  # temporary CoCoA checkout
    invalid,  # disallowed package folder name
):
    """Reject a path in a package name before using it as a link target.

    An installation key that can name a parent directory could otherwise make a
    managed path point outside its package.

    Arguments:
      root = temporary CoCoA checkout.
      invalid = disallowed package folder name.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write(f"\nexport BFMT_NAME={invalid}\n")
    run = session(root=root, script="source ./start_cocoa.sh && exit 1\nexit 0")
    assert invalid in run.stderr and "BFMT_NAME" in run.stderr


def test_manager_checks_checkout(
    root,  # temporary CoCoA checkout
    tmp_path,  # pytest directory for independent checkouts
):
    """Reject a ROOTDIR supplied by another checkout.

    Checking the diagnostic ensures that the failure identifies both paths before
    a user removes anything.

    Arguments:
      root = temporary CoCoA checkout.
      tmp_path = pytest directory for independent checkouts.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    run = session(
        root=root,
        script="""
export ROOTDIR="$OTHER"
.local/bin/python3 -IBS installation_scripts/managed_links.py stop all && exit 1
exit 0
""",
        overrides={"OTHER": str(tmp_path)},
    )
    assert str(root) in run.stderr and str(tmp_path) in run.stderr


def test_redirected_cobaya(
    root,  # temporary CoCoA checkout
    tmp_path,  # pytest directory for independent checkouts
):
    """Protect a second checkout reached through a redirected theory folder.

    Using the same link name in two checkouts must not permit one to add entries
    to the other.

    Arguments:
      root = temporary CoCoA checkout.
      tmp_path = pytest directory for independent checkouts.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    folder = root / "cobaya/cobaya/theories"
    foreign = tmp_path / "other"
    folder.rename(foreign)
    folder.symlink_to(foreign)
    run = session(root=root, script="source ./start_cocoa.sh && exit 1\nexit 0")
    assert str(foreign) in run.stderr
    assert not list(foreign.iterdir())


def test_cold_concurrent_starts(root):
    """Exercise creation when ten shells find the same missing links.

    A second creator must accept a correct link made by a competing start. A
    temporary name shared by all processes would allow the wrong target or a
    spurious failure.

    Arguments:
      root = temporary CoCoA checkout.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    children = [
        subprocess.Popen(
            args=command(script="source ./start_cocoa.sh"),
            cwd=root,
            env=environment(root=root),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(10)
    ]
    try:
        for child in children:
            errors = child.communicate(timeout=30)[1]
            assert 0 == child.returncode, errors
            assert "File exists" not in errors
        assert all(p.is_symlink() for p in paths(root=root))
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait()


def test_disabled_package_is_left_in_place(root):
    """Warn when a disabled package is still linked.

    Removing the link on a new start could interrupt a chain that still needs the
    previous selection.

    Arguments:
      root = temporary CoCoA checkout.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    session(root=root, script="source ./start_cocoa.sh")
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("export IGNORE_FASTPT_CODE=1\n")
    run = session(root=root, script="source ./start_cocoa.sh")
    assert "Disabled package still linked" in run.stderr
    assert paths(root=root)[4].is_symlink()


@pytest.mark.parametrize("foreign_link", [False, True])
def test_bacco_conflict(
    root,  # temporary CoCoA checkout
    foreign_link,  # whether the collision is a symlink or a directory
):
    """Protect user content at the BACCO registration path.

    A directory or foreign link with a familiar name must survive both a failed
    registration and manual cleanup.

    Arguments:
      root = temporary CoCoA checkout.
      foreign_link = whether the collision is a symlink or a directory.

    Raises:
      AssertionError if the real shell result or the link state differs.
    """
    path = root / "cobaya/cobaya/theories/bacco_bispectrum"
    if foreign_link:
        path.symlink_to(root / "projects")
    else:
        path.mkdir()
    run = session(
        root=root,
        script="""
source ./start_cocoa.sh && exit 1
source ./stop_cocoa.sh || exit 2
""",
        interactive=True,
    )
    assert f"BACCO link conflict at {path}" in run.stderr
    if foreign_link:
        assert f"Kept unmanaged link {path} -> {root / 'projects'}" in run.stderr
    assert path.is_dir() and path.is_symlink() == foreign_link


def test_no_python_keeps_links_and_explains_why(root):
    """Do not claim cleanup when the old environment has been moved.

    Arguments:
      root = temporary checkout with a private interpreter.

    Raises:
      AssertionError if stop removes a link or silently skips cleanup.
    """
    session(root=root, script="source ./start_cocoa.sh")
    (root / ".local").rename(root / "old")
    run = session(
        root=root,
        script="source ./stop_cocoa.sh",
        interactive=True,
    )
    assert ".local/bin/python3 is missing" in run.stderr
    assert all(link.is_symlink() for link in paths(root=root))
