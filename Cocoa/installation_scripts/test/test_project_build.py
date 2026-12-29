"""Check the RAM build of the project libraries with two small projects.

project_build.sh builds every enabled Cosmolike project in one temporary
build tree and then installs the finished libraries. These tests write a
small Cocoa checkout in a temporary folder, with two projects named lsst_y1
and desi. Each project compiles a C file with one static counter and a C++
file with its Python entry point, PyInit_<module>. The build test needs a C
and a C++ compiler (cc and c++) and is skipped without them.

The four tests cover these cases.

- A build of both projects in one tree, also with a renamed Cosmolike Core
  folder. The tree is removed at the end, both libraries replace the old
  ones, each library holds the path of the installed .local/lib, the object
  files in the project folders stay, and each library keeps its own
  counter. A compile error or a missing entry point in the second project,
  lsst_y1, which builds after desi, stops the build and keeps both old
  libraries. A header link without a target selects the ordinary build
  before any compiler runs.
- The choice of projects, where IGNORE_COSMOLIKE_DESI_CODE leaves out desi.
- The cgroup v2 memory estimate on sample files, with clean, dirty and
  malformed memory.stat contents and a limit on the parent group.
- A SIGTERM to the helper alone while a Make recipe runs. The recipe gets
  the signal through the process group of the build and ends with one last
  write, and only then is the tree removed.

Each test runs project_build.sh in a separate bash process, which sources
the file and calls one of its functions with explicit arguments, so no
function of the helper is replaced.
"""

from pathlib import Path
import os
import shutil
import signal
import subprocess
import sys
import time

import pytest


# SCRIPTS = installation_scripts, DRIVER = the helper under test, SURVEYS =
# the two projects of the small checkout, and BUILD = the bash command that
# sources DRIVER ($1) and runs build_projects in the checkout, with the
# scratch folder ($2) and empty stand-ins for the NumPy and pybind11 headers
SCRIPTS = Path(__file__).resolve().parents[1]
DRIVER = SCRIPTS / "project_build.sh"
SURVEYS = ("lsst_y1", "desi")
BUILD = """
source "$1" && export ROOTDIR="$PWD" &&
    build_projects "$2" "$ROOTDIR/numpy" "$ROOTDIR/pybind"
"""


def prepare_checkout(
    root,  # small checkout in the test folder
    broken,  # compilation or loading failure in the second project
):
    """Write a small Cocoa checkout with two projects that the helper can build.

    The checkout holds what a project build reads.

    - prefix/include beside the checkout, the include folder of the test's
      CONDA_PREFIX, and the empty folders numpy and pybind, which stand in
      for the NumPy and pybind11 headers.
    - installation_scripts/flags_check.sh and flags_derived.sh, copied from
      this repository, and .local/bin/python, a link to the Python that runs
      the tests.
    - .local/include/number.h, a shared header with INITIAL = 42.
    - external_modules/code/cosmolike_core, or renamed_core for the renamed
      case, with the folders cosmolike, cfastpt and log.c, each also reached
      through a link of the same name, as in an installed Cocoa.
    - Two BiHalofit headers, the kernel header including the table header
      with OFFSET = 1.
    - cosmolike/state.c, which includes number.h and the kernel header. Its
      static counter starts at INITIAL, and advance() adds OFFSET at each
      call. The build therefore fails when a header is missing from the tree.
    - For each project, an old library with the bytes "previous", an object
      file keep.o that must stay, a header local.d/value.hpp of its own that
      interface.cpp includes (a folder named like a dependency file, which
      the copy must keep), a MakefileCosmolike, and a compile script with
      the cd and make steps of a real one.

    The Makefile checks that number.h is found through ROOTDIR and that
    keep.o is absent from the build folder. Its include flag names the
    Cosmolike Core folder through $(COSMOLIKE_NAME), so the renamed case
    needs the link of that name in the build tree. It writes ROOTDIR into
    the file named by OBSERVED and links state.c and interface.cpp into
    cosmolike_<name>_interface.so.

    Arguments:
      root   = folder of the small checkout, created here
      broken = "compile" for a C++ error in lsst_y1, "load" for an lsst_y1
               library whose entry point has another name, "renamed" for a
               Cosmolike Core folder named renamed_core, or another value
               (None, "stage") for two good projects

    Side effects:
      writes the checkout below root.
    """
    (root.parent / "prefix/include").mkdir(parents=True)
    (root / "numpy").mkdir(parents=True)
    (root / "pybind").mkdir()
    scripts = root / "installation_scripts"
    scripts.mkdir(parents=True)
    for name in ("flags_check.sh", "flags_derived.sh"):
        shutil.copyfile(src=SCRIPTS / name, dst=scripts / name)
    python = root / ".local/bin/python"
    python.parent.mkdir(parents=True)
    python.symlink_to(sys.executable)
    includes = root / ".local/include"
    includes.mkdir()
    (includes / "number.h").write_text("#define INITIAL 42\n")
    code = root / "external_modules/code"
    core = code / ("renamed_core" if "renamed" == broken else "cosmolike_core")
    for name in ("cosmolike", "cfastpt", "log.c"):
        original = core / name
        original.mkdir(parents=True)
        (code / name).symlink_to(original, target_is_directory=True)
    (code / "simde/simde").mkdir(parents=True)
    theory = core / "theory/bihalofit"
    theory.mkdir(parents=True)
    (theory / "bihalofit_table.h").write_text("#define OFFSET 1\n")
    (theory / "bihalofit_kernel.h").write_text('#include "bihalofit_table.h"\n')
    (code / "cosmolike/state.c").write_text(
        '#include "number.h"\n'
        '#include "theory/bihalofit/bihalofit_kernel.h"\n'
        "static int value = INITIAL;\n"
        "int advance(void) { return value += OFFSET; }\n"
    )
    for name in SURVEYS:
        project = root / "projects" / name
        target = project / "interface"
        target.mkdir(parents=True)
        module = "cosmolike_" + name + "_interface"
        (target / (module + ".so")).write_bytes(b"previous")
        (target / "keep.o").write_text("preserve")
        (target / "local.d").mkdir()
        (target / "local.d/value.hpp").write_text("#define VALUE 1\n")
        (project / "scripts").mkdir()
        (project / "scripts" / ("compile_" + name + ".sh")).write_text(
            'cd "$ROOTDIR/projects/' + name + '/interface" || return 1\n'
            'make -f MakefileCosmolike clean || return 1\n'
            'make -f MakefileCosmolike all || return 1\n'
        )
        entry = module
        if "lsst_y1" == name and "load" == broken:
            entry = "unexpected"
        source = 'extern "C" void *PyInit_' + entry + '(void) { return 0; }\n'
        if "lsst_y1" == name and "compile" == broken:
            source = '#error "intentional build failure"\n'
        (target / "interface.cpp").write_text('#include "local.d/value.hpp"\n' + source)
        shared = "-dynamiclib" if "darwin" == sys.platform else "-shared"
        (target / "MakefileCosmolike").write_text(
            "CFLAGS = -I$(ROOTDIR)/.local/include "
            "-I$(ROOTDIR)/external_modules/code/$(COSMOLIKE_NAME)\n"
            "LDFLAGS = -Wl,-rpath,$(ROOTDIR)/.local/lib\n"
            "all:\n"
            "\t@test -f $(ROOTDIR)/.local/include/number.h\n"
            "\t@test ! -e keep.o\n"
            "\t@echo $(ROOTDIR) >> $(OBSERVED)\n"
            "\t$(CC) $(CFLAGS) -fPIC -c $(ROOTDIR)/external_modules/code/"
            "cosmolike/state.c -o state.o\n"
            "\t$(CXX) " + shared + " $(LDFLAGS) -fPIC -o " + module + ".so "
            "state.o interface.cpp\n"
            "clean:\n"
            "\trm -f *.o *.so\n"
        )


@pytest.mark.parametrize("broken", ["stage", "compile", "load", "renamed", None])
def test_project_build(
    tmp_path,  # isolated root
    broken,  # failure to exercise, if any
):
    """Build two projects in one tree, and check what a failure leaves behind.

    A separate bash process runs BUILD with MNT=2, so two tar processes copy
    the files, and exits with the status of build_projects. The projects
    build in the order of their folder names, desi first.

    With "stage", a link without a target in .local/include stops the copy
    of the headers. The status must be 99, the output names dangling.h, no
    Makefile has run, and scratch is empty. In every other case these checks
    hold.

    - Both builds wrote the same ROOTDIR, a folder directly in scratch, so
      the two projects used one build tree.
    - scratch is empty at the end, so the tree was removed.
    - keep.o is still in each project folder, and no temporary library copy
      (.<library name>-<random>) is left.

    With "compile" or "load", the status is 1, the output holds the
    compiler's or the loader's message and says that the previous libraries
    do not contain your changes, and both old libraries keep the
    bytes "previous". After a compile error in lsst_y1, the library of desi,
    built first, is not installed either. After a missing lsst_y1 entry
    point, both libraries were built and copied, and neither is renamed into
    place.

    With None or "renamed", both libraries are installed, and each holds the
    path of the installed .local/lib, its run-time library path, not a path
    in the build tree. One process then loads both. advance() of lsst_y1
    returns 43, then 44, and advance() of desi returns 43, so each library
    keeps its own counter. A build that shared this counter
    between projects, left the tree behind or installed a library before
    every library loaded fails these checks.

    Arguments:
      tmp_path = private folder supplied by pytest
      broken   = "stage", "compile", "load", "renamed" or None

    Raises:
      AssertionError when a check fails, and subprocess.CalledProcessError
      when the two installed libraries cannot be loaded together.
    """
    if not shutil.which("cc") or not shutil.which("c++"):
        pytest.skip("requires a C and C++ compiler")
    root = tmp_path / "Cocoa"
    prepare_checkout(root=root, broken=broken)
    if "stage" == broken:
        (root / ".local/include/dangling.h").symlink_to("absent.h")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    log = tmp_path / "observed"
    # Without the make settings of the caller and the Conda compiler names,
    # the build uses cc and c++ from PATH and copies no system headers
    env = {"PATH": os.environ["PATH"]}
    env.update(
        HOME=str(tmp_path),
        CONDA_PREFIX=str(tmp_path / "prefix"),
        COSMOLIKE_NAME="renamed_core" if "renamed" == broken else "cosmolike_core",
        OBSERVED=str(log),
        MNT="2",
        CC="cc",
        CXX="c++",
        TMPDIR=str(tmp_path),
    )
    result = subprocess.run(
        args=["bash", "-c", BUILD, "bash", str(DRIVER), str(scratch)],
        env=env,
        cwd=root,
        text=True,
        capture_output=True,
        timeout=120,
    )
    if "stage" == broken:
        assert 99 == result.returncode, result.stderr
        assert "dangling.h" in result.stderr
        assert not log.exists()
        assert not list(scratch.iterdir())
        return
    success = broken in (None, "renamed")
    if not success:
        assert 1 == result.returncode
        assert "do not contain your changes" in result.stderr
        if "compile" == broken:
            assert "intentional build failure" in result.stderr
        else:
            assert "PyInit_cosmolike_lsst_y1_interface" in result.stderr
    else:
        assert 0 == result.returncode, result.stderr
    paths = log.read_text().splitlines()
    assert 2 == len(paths)
    assert paths[0] == paths[1]
    assert scratch.resolve() == Path(paths[0]).parent
    assert not list(scratch.iterdir())
    products = []
    for name in SURVEYS:
        folder = root / "projects" / name / "interface"
        library = folder / ("cosmolike_" + name + "_interface.so")
        assert "preserve" == (folder / "keep.o").read_text()
        assert not list(folder.glob(".*.so-*"))
        if not success:
            assert b"previous" == library.read_bytes()
        else:
            assert os.fsencode(root / ".local/lib") in library.read_bytes()
        products.append(str(library))
    if success:
        check = """
import ctypes
import sys

left = ctypes.CDLL(sys.argv[1])
right = ctypes.CDLL(sys.argv[2])
assert 43 == left.advance()
assert 44 == left.advance()
assert 43 == right.advance()
"""
        subprocess.run(
            args=[sys.executable, "-IB", "-c", check] + products,
            env=env,
            check=True,
            timeout=30,
        )


@pytest.mark.parametrize(
    "stats, available",
    [
        ("inactive_file 500\nactive_file 80\nfile_dirty 30\nfile_writeback 40\n"
         "shmem 100\n", 710),
        ("inactive_file 900\n", 1000),
        ("active_file 30\nfile_dirty 50\n", 200),
        ("inactive_file 800\nfile_writeback invalid\n", 200),
        ("active_file 800\nfile_dirty -1\n", 200),
        ("inactive_file 800\nincomplete\n", 200),
        (None, 200),
    ],
)
def test_cgroup_memory(
    tmp_path,  # temporary cgroup hierarchy
    stats,  # memory.stat contents, or None for a missing file
    available,  # free bytes before the limit on the parent group
):
    """Check the cgroup v2 memory estimate of project_build.sh on sample files.

    The sample hierarchy has a root group and one job group, which the
    membership file names on its cgroup v2 line (0::/job), next to a cgroup
    v1 line that must be ignored. The job group has
    memory.max 1000 and memory.current 800, and the root memory.current 60.
    Each set of memory.stat counters runs twice, once with no root limit
    ("max") and once with a root limit of 780, which leaves 720 bytes.

    cgroup_memory must accept the expected number of bytes and refuse one
    byte more. Clean file cache (inactive_file + active_file - file_dirty -
    file_writeback) counts as free up to memory.current, and shmem does not
    count. A negative result, a value that is not a whole number, a row
    without a value or a missing memory.stat gives no credit. A check that
    ignored the root limit, or credited more file cache than the job uses,
    fails one of the cases.

    Arguments:
      tmp_path  = private folder supplied by pytest
      stats     = memory.stat text of the job group, or None for no file
      available = bytes that the job group leaves without a root limit

    Raises:
      subprocess.CalledProcessError when a check in bash fails.
    """
    groups = tmp_path / "groups"
    job = groups / "job"
    job.mkdir(parents=True)
    (tmp_path / "membership").write_text("1:cpu:/other\n0::/job\n")
    (groups / "memory.current").write_text("60")
    (job / "memory.max").write_text("1000")
    (job / "memory.current").write_text("800")
    if stats is not None:
        (job / "memory.stat").write_text(stats)
    check = """
source "$1" && cgroup_memory "$PWD/groups" "$PWD/membership" "$2" &&
    ! cgroup_memory "$PWD/groups" "$PWD/membership" "$(($2 + 1))"
"""
    for limit, expected in (("max", available), ("780", min(available, 720))):
        (groups / "memory.max").write_text(limit)
        subprocess.run(
            args=["bash", "-c", check, "bash", str(DRIVER), str(expected)],
            cwd=tmp_path,
            env={"PATH": os.environ["PATH"]},
            check=True,
            timeout=15,
        )


def test_project_selection(tmp_path):
    """Check that an IGNORE key leaves its project out of the RAM build.

    Two projects have compile scripts, and IGNORE_COSMOLIKE_DESI_CODE=1 is
    set. select_projects must leave only lsst_y1 in PROJECTS. A helper that
    ignored the key would build a project that the user switched off.

    Arguments:
      tmp_path = private folder supplied by pytest, used as the Cocoa folder

    Raises:
      subprocess.CalledProcessError when the check in the separate process
      fails.
    """
    for name in SURVEYS:
        scripts = tmp_path / "projects" / name / "scripts"
        scripts.mkdir(parents=True)
        (scripts / ("compile_" + name + ".sh")).touch()
    env = {
        "PATH": os.environ["PATH"],
        "IGNORE_COSMOLIKE_DESI_CODE": "1",
    }
    check = """
source "$1" && ROOTDIR="$PWD" && select_projects &&
    [[ "${#PROJECTS[@]}" == 1 && "${PROJECTS[0]}" == lsst_y1 ]]
"""
    subprocess.run(
        args=["bash", "-c", check, "bash", str(DRIVER)],
        cwd=tmp_path,
        env=env,
        check=True,
        timeout=15,
    )


def test_interrupt_cleanup(tmp_path):
    """Check that SIGTERM to the helper alone stops the build and removes the tree.

    desi is switched off (IGNORE_COSMOLIKE_DESI_CODE=1), so only lsst_y1
    builds. Its Makefile runs worker.py in place of the compilers. The worker
    reports that it runs and then waits. On SIGTERM it waits a moment, writes
    last.o into the build folder, as a compiler that is stopping may still
    do, and exits. The test sends SIGTERM to the bash
    process of the build alone, as kill does. Its trap must pass the signal
    to the process group of the compile script, wait for the worker, and only
    then remove the tree.

    The helper must then exit with 128 + SIGTERM, the worker must have
    finished its write, scratch must be empty, and the old library must keep
    the bytes "previous". A helper that removed the tree while the worker
    still wrote, or that never signalled the group, fails one of these
    checks.

    Arguments:
      tmp_path = private folder supplied by pytest

    Raises:
      AssertionError when a check fails, and subprocess.TimeoutExpired when
      the helper does not end.
    """
    root = tmp_path / "Cocoa"
    prepare_checkout(root=root, broken=None)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    survey = root / "projects/lsst_y1/interface"
    # The new Makefile runs worker.py with the installed Python in place of
    # the compilers, and its clean target does nothing
    (survey / "MakefileCosmolike").write_text(
        "clean:\n\t@true\n"
        "all:\n\t@$(PYTHON) -IB worker.py\n"
    )
    # worker.py creates HOME/ready once it runs. On SIGTERM it waits 0.3 s,
    # writes last.o in the build folder and creates HOME/finished, so the test
    # can tell whether the helper waited for it.
    (survey / "worker.py").write_text("""
import os
from pathlib import Path
import signal
import time

home = Path(os.environ["HOME"])
work = Path.cwd()

def finish(signum, frame):
    time.sleep(0.3)
    (work / "last.o").write_bytes(b"done")
    (home / "finished").touch()
    raise SystemExit(0)

signal.signal(signal.SIGTERM, finish)
(home / "ready").touch()
time.sleep(15)
""")
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "CONDA_PREFIX": str(tmp_path / "prefix"),
        "IGNORE_COSMOLIKE_DESI_CODE": "1",
    }
    with subprocess.Popen(
        args=["bash", "-c", BUILD, "bash", str(DRIVER), str(scratch)],
        cwd=root,
        env=env,
    ) as process:
        # Wait until the worker runs, then send SIGTERM to the helper alone
        try:
            deadline = time.monotonic() + 20
            while not (tmp_path / "ready").exists() and time.monotonic() < deadline:
                assert process.poll() is None
                time.sleep(0.02)
            assert (tmp_path / "ready").exists()
            process.terminate()
            assert 128 + signal.SIGTERM == process.wait(timeout=12)
        finally:
            if process.poll() is None:
                process.kill()
    assert (tmp_path / "finished").is_file()
    assert not list(scratch.iterdir())
    previous = survey / "cosmolike_lsst_y1_interface.so"
    assert b"previous" == previous.read_bytes()
