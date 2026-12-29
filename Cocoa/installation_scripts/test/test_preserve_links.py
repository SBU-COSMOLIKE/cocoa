"""Exercise real sourced sessions and their links in temporary checkouts."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest


COCOA = Path(__file__).resolve().parents[2]
SCRIPTS = COCOA / "installation_scripts"
PROJECT = "sample_survey"


def checkout(directory):
    """Make a checkout with a real venv and four distinct project link targets."""
    directory.mkdir()
    root = directory.resolve()
    for file in ("start_cocoa.sh", "stop_cocoa.sh", "set_installation_options.sh",
                 "setup_cocoa.sh", "compile_cocoa.sh"):
        shutil.copyfile(COCOA / file, root / file)
    folder = root / "installation_scripts"
    folder.mkdir()
    for file in SCRIPTS.iterdir():
        if file.is_file() and file.suffix in (".py", ".sh"):
            shutil.copyfile(file, folder / file.name)
    for relative in ("external_modules/code", "external_modules/data",
                     "cobaya/cobaya/likelihoods", "cobaya/cobaya/theories"):
        (root / relative).mkdir(parents=True)
    for name in ("interface", "likelihood", "data", "theory"):
        target = root / "projects" / PROJECT / name
        target.mkdir(parents=True)
        (target / "sample.txt").write_text("readable")
    (root / "projects" / PROJECT / "chains").mkdir()
    (root / "projects" / PROJECT / "chains/active.txt").write_text("untouched")
    (root / "external_modules/code/PyFAST-PT").mkdir()
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("\nexport IGNORE_BIHALOFIT_CODE=1\n")
    subprocess.run([sys.executable, "-B", "-m", "venv", "--without-pip", str(root / ".local")],
                   check=True, timeout=30)
    return root


@pytest.fixture
def root(tmp_path):
    return checkout(tmp_path / "cocoa")


def paths(root):
    return [
        root / "external_modules/code" / PROJECT,
        root / "external_modules/data" / PROJECT,
        root / "cobaya/cobaya/likelihoods" / PROJECT,
        root / "cobaya/cobaya/theories" / PROJECT,
        root / "cobaya/cobaya/theories/fastpt",
    ]


def command(script, interactive=False):
    return ["/bin/bash", "--noprofile", "--norc", "-ic" if interactive else "-c", script]


def environment(root, **values):
    return dict(PATH=os.environ["PATH"], HOME=str(root), CONDA_PREFIX=sys.base_prefix,
                PYTHONDONTWRITEBYTECODE="1", **values)


def session(root, script, interactive=False, **values):
    run = subprocess.run(command(script, interactive), cwd=root, env=environment(root, **values),
                         capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stdout + run.stderr
    return run


def test_keep_links_and_restore_environment(root):
    session(root, """
unset LD_LIBRARY_PATH
source ./start_cocoa.sh || exit 1
source ./stop_cocoa.sh --preserve-links || exit 2
[[ -z ${ROOTDIR+x} && -z ${LD_LIBRARY_PATH+x} && -z ${VIRTUAL_ENV+x} ]] || exit 3
""", interactive=True)
    assert all(link.is_symlink() for link in paths(root))
    assert (root / "projects" / PROJECT / "chains/active.txt").read_text() == "untouched"


def test_manual_stop_removes_only_owned_links(root):
    session(root, "source ./start_cocoa.sh")
    foreign = root / "personal"
    foreign.mkdir()
    script = f"""
source ./start_cocoa.sh || exit 1
mv projects/{PROJECT} projects/renamed || exit 2
rm external_modules/code/{PROJECT} external_modules/data/{PROJECT}
echo keep > external_modules/code/{PROJECT}
ln -s "$PWD/personal" external_modules/data/{PROJECT}
source ./stop_cocoa.sh || exit 3
[[ -z ${{ROOTDIR+x}} ]] || exit 4
"""
    session(root, script, interactive=True)
    code, data, like, theory, fastpt = paths(root)
    assert code.read_text() == "keep\n"
    assert data.is_symlink() and data.resolve() == foreign
    assert not any(os.path.lexists(link) for link in (like, theory, fastpt))
    assert (root / "projects/renamed/chains/active.txt").read_text() == "untouched"


@pytest.mark.parametrize("interactive,slurm,nested", [
    (False, "", False), (True, "421", False), (True, "", True),
])
def test_indirect_stop_keeps_links(root, interactive, slurm, nested):
    script = "source ./stop_cocoa.sh"
    if nested:
        (root / "nested.sh").write_text(script + "\n")
        script = "source ./nested.sh"
    session(root, "source ./start_cocoa.sh || exit 1\n" + script +
            "\n[[ -z ${ROOTDIR+x} ]] || exit 2", interactive=interactive, SLURM_JOB_ID=slurm)
    assert all(link.is_symlink() for link in paths(root))


def test_wrong_option_never_deletes_links(root):
    session(root, """
source ./start_cocoa.sh || exit 1
source ./stop_cocoa.sh --preserve-link && exit 2
source ./stop_cocoa.sh --preserve-links || exit 3
""", interactive=True)
    assert all(link.is_symlink() for link in paths(root))


def test_switch_and_wrong_checkout(root, tmp_path):
    other = checkout(tmp_path / "other")
    session(root, """
source ./start_cocoa.sh || exit 1
cd "$OTHER" || exit 2
source ./stop_cocoa.sh || exit 3
[[ "$PWD" -ef "$OTHER" && -z ${ROOTDIR+x} ]] || exit 4
cd "$FIRST" && source ./start_cocoa.sh || exit 5
cd "$OTHER" && source ./start_cocoa.sh || exit 6
[[ "$ROOTDIR" -ef "$OTHER" && "$PWD" -ef "$OTHER" && "$VIRTUAL_ENV" -ef "$OTHER/.local" ]] || exit 7
source ./stop_cocoa.sh --preserve-links || exit 8
""", interactive=True, FIRST=str(root), OTHER=str(other))
    for location in (root, other):
        assert all(link.is_symlink() for link in paths(location))


def test_conflict_and_failure_preserve_the_other_links(root):
    session(root, "source ./start_cocoa.sh")
    links = paths(root)
    links[2].unlink()
    links[2].symlink_to(root / "projects")
    session(root, """
source ./start_cocoa.sh && exit 1
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 2
""")
    assert links[2].resolve() == root / "projects"
    assert all(link.is_symlink() for link in links)
    assert not (root / "projects/likelihood").exists()


def test_concurrent_starts_leave_a_live_reader_undisturbed(root):
    ignore = root / "projects/.gitignore"
    ignore.write_text("user rule\n")
    session(root, "source ./start_cocoa.sh")
    links = paths(root)
    original = [link.lstat().st_ino for link in links]
    run = command("""
set -- -d
source ./start_cocoa.sh || exit 1
source ./start_cocoa.sh || exit 2
source ./stop_cocoa.sh --preserve-links || exit 3
""")
    children = [subprocess.Popen(run, cwd=root, env=environment(root),
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for _ in range(10)]
    checks = 0
    deadline = time.monotonic() + 30
    try:
        while any(child.poll() is None for child in children):
            assert time.monotonic() < deadline
            for link in links[:4]:
                assert (link / "sample.txt").read_text() == "readable"
            assert original == [link.lstat().st_ino for link in links]
            checks += 1
            time.sleep(0.005)
        assert all(child.wait() == 0 for child in children)
        assert checks > 0
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait()
    assert ignore.read_text() == "user rule\n"

@pytest.mark.parametrize("runner", ["setup", "compile"])
def test_internal_stop_on_runner_error(root, runner):
    """An invalid argument must fail before any download or build."""
    session(root, "source ./start_cocoa.sh")
    original = [p.lstat().st_ino for p in paths(root)]
    session(root, """
source ./start_cocoa.sh || exit 1
source "./${RUNNER}_cocoa.sh" --invalid-option && exit 2
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 3
""", interactive=True, RUNNER=runner)
    assert original == [p.lstat().st_ino for p in paths(root)]


def test_restart_adds_only_the_new_package(root):
    """A package installed after the first start needs one new link."""
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("export IGNORE_BFMT_CODE=1\n")
    session(root, "source ./start_cocoa.sh")
    original = [p.lstat().st_ino for p in paths(root)]
    new = root / "external_modules/code/new_bfmt_local"
    new.mkdir()
    (root / "second.sh").write_text(
        'source ./set_installation_options.sh || return 1\n'
        'unset IGNORE_BFMT_CODE\nexport BFMT_NAME=new_bfmt_local\n'
    )
    session(root, """
source ./start_cocoa.sh || exit 1
export SET_INSTALLATION_OPTIONS="$PWD/second.sh"
source ./start_cocoa.sh || exit 2
[[ -z ${IGNORE_BFMT_CODE:-} && -L cobaya/cobaya/theories/bfmt ]] || exit 3
source ./stop_cocoa.sh --preserve-links || exit 4
""")
    assert original == [p.lstat().st_ino for p in paths(root)]
    assert (root / "cobaya/cobaya/theories/bfmt").resolve() == new


def test_package_installed_after_start(root):
    """A newly installed package is immediately visible in the active shell."""
    (root / "external_modules/code/PyFAST-PT").rmdir()
    session(root, """
source ./start_cocoa.sh || exit 1
mkdir external_modules/code/PyFAST-PT || exit 2
[[ cobaya/cobaya/theories/fastpt -ef external_modules/code/PyFAST-PT ]] || exit 3
""")


def test_changed_emulator_folder_can_be_cleaned_from_an_idle_shell(root):
    """Clean old names only on request, including after a failed activation."""
    session(root, "source ./start_cocoa.sh")
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("export EMULTRF_NAME=second\n")
    session(root, """
source ./start_cocoa.sh && exit 1
[[ -L cobaya/cobaya/theories/emulmps ]] || exit 2
source ./stop_cocoa.sh || exit 3
[[ ! -L cobaya/cobaya/theories/emulmps ]] || exit 4
source ./start_cocoa.sh || exit 5
[[ $(readlink cobaya/cobaya/theories/emulmps) == "$PWD/external_modules/code/emulators/second/emulmps" ]]
""", interactive=True)


def test_data_on_another_disk(root, tmp_path):
    data = root / "external_modules/data"
    disk = tmp_path / "external"
    data.rename(disk)
    data.symlink_to(disk, target_is_directory=True)
    (disk / "personal").write_text("keep")
    session(root, "source ./start_cocoa.sh")
    assert (disk / PROJECT / "sample.txt").read_text() == "readable"
    session(root, "source ./stop_cocoa.sh", interactive=True)
    assert not (disk / PROJECT).is_symlink()
    assert data.is_symlink() and (disk / "personal").read_text() == "keep"


def test_failed_cleanup_still_deactivates(root):
    session(root, """
source ./start_cocoa.sh || exit 1
mv installation_scripts/managed_links.py installation_scripts/hidden.py || exit 2
source ./stop_cocoa.sh && exit 3
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 4
""", interactive=True)


def test_inherited_arguments_do_not_block_deactivation(root):
    session(root, """
source ./start_cocoa.sh || exit 1
set -- --some-parent-option
source ./stop_cocoa.sh || exit 2
[[ -z ${ROOTDIR+x} && -z ${VIRTUAL_ENV+x} ]] || exit 3
""")
    assert all(path.is_symlink() for path in paths(root))


def test_preserve_from_subdirectory_and_foreign_file(root):
    """Stop should not change cwd, a user file or an unrelated environment."""
    session(root, """
source ./start_cocoa.sh || exit 1
cd projects || exit 2
source ../stop_cocoa.sh --preserve-links || exit 3
[[ "$PWD" -ef "$EXPECTED" && -z ${ROOTDIR+x} ]] || exit 4
""", EXPECTED=str(root / "projects"))
    like = paths(root)[2]
    like.unlink()
    like.write_text("private")
    session(root, "source ./start_cocoa.sh && exit 1\nexit 0")
    assert like.read_text() == "private"


def test_cleanup_relinks_a_waiting_job(root):
    """After intentional cleanup a later start reinstates all links."""
    session(root, "source ./start_cocoa.sh && source ./stop_cocoa.sh", interactive=True)
    assert all(not os.path.lexists(p) for p in paths(root))
    session(root, "source ./start_cocoa.sh")
    assert all(p.is_symlink() and p.exists() for p in paths(root))


def test_project_added_after_first_start(root):
    """Register a new project once, retaining existing ignore entries."""
    session(root, "source ./start_cocoa.sh")
    ignore = root / "projects/.gitignore"
    with ignore.open("a") as out:
        out.write("personal\n")
    (root / "projects/later/data").mkdir(parents=True)
    session(root, "source ./start_cocoa.sh && source ./start_cocoa.sh")
    assert (root / "external_modules/data/later").resolve() == root / "projects/later/data"
    assert ignore.read_text().splitlines() == [PROJECT, ".gitignore", "personal", "later"]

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
def test_cleanup_after_package_name_reverts(root, key, subpath):
    """After a name change, clean the idle checkout and let it start again."""
    with (root / "set_installation_options.sh").open("a") as settings:
        settings.write("unset IGNORE_COSMOPOWER_CODE IGNORE_LIPOP_LIKELIHOOD_CODE\n")
    (root / "custom.sh").write_text(
        f"source ./set_installation_options.sh || return 1\nexport {key}=previous_name\n"
    )
    session(root, """
export SET_INSTALLATION_OPTIONS="$PWD/custom.sh"
source ./start_cocoa.sh || exit 1
[[ "$(readlink "$LINK")" == *previous_name* ]] || exit 2
source ./start_cocoa.sh && exit 3
[[ -L "$LINK" && -z ${ROOTDIR+x} ]] || exit 4
source ./stop_cocoa.sh || exit 5
[[ ! -L "$LINK" ]] || exit 6
source ./start_cocoa.sh || exit 7
[[ -L "$LINK" && "$(readlink "$LINK")" != *previous_name* ]] || exit 8
""", interactive=True, LINK=subpath)


def test_read_only_ignore_file_cannot_block_activation(root):
    """Creating a missing project link does not require writing an ignore file."""
    path = root / "projects/.gitignore"
    path.write_text("unchanged\n.gitignore\n")
    path.chmod(0o444)
    if os.access(path, os.W_OK):
        pytest.skip("This account can write to a read-only file")
    run = session(root, "source ./start_cocoa.sh")
    assert "could not update" in run.stderr and str(path) in run.stderr
    assert path.read_text() == "unchanged\n.gitignore\n"
    assert all(p.is_symlink() for p in paths(root))
