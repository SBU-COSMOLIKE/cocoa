"""Check the RAM build of the project libraries with two small projects.

project_build.py builds every enabled Cosmolike project in one temporary
build tree and then installs the finished libraries. These tests write a
small Cocoa checkout in a temporary folder, with two projects named lsst_y1
and desi. Each project compiles a C file with one static counter and a C++
file with its Python entry point, PyInit_<module>. The build test needs a C
and a C++ compiler (cc and c++) and is skipped without them.

The three tests cover these cases.

- A build of both projects in one tree, also with a renamed Cosmolike Core
  folder. The tree is removed at the end, both libraries replace the old
  ones, each library holds the path of the installed .local/lib, the object
  files in the project folders stay, and each library keeps its own
  counter. A compile error or a missing entry point in the
  second project stops the build and keeps both old libraries. A header
  link without a target selects the ordinary build before any compiler
  runs.
- The choice of projects, where IGNORE_COSMOLIKE_DESI_CODE leaves out desi.
- A SIGTERM to the helper alone while a Make recipe runs. The recipe gets
  the signal through the process group of the build and ends with one last
  write, and only then is the tree removed.

Each test runs the helper in a separate Python process through runpy, with
explicit arguments, so no function of the helper is replaced.
"""

from pathlib import Path
import os
import shutil
import signal
import subprocess
import sys
import time

import pytest


# SCRIPTS = installation_scripts, DRIVER = the helper under test, and
# SURVEYS = the two projects of the small checkout (both in PROJECTS)
SCRIPTS = Path(__file__).resolve().parents[1]
DRIVER = SCRIPTS / "project_build.py"
SURVEYS = ("lsst_y1", "desi")


def prepare_checkout(
    root,  # small checkout in the test folder
    broken,  # compilation or loading failure in the second project
):
    """Write a small Cocoa checkout with two projects that the helper can build.

    The checkout holds what a project build reads.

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
      file keep.o that must stay, a header local/value.hpp of its own that
      interface.cpp includes, a MakefileCosmolike, and a compile script with
      the cd and make steps of a real one.

    The Makefile checks that number.h is found through ROOTDIR and that
    keep.o is absent from the build folder. Its include flag names the
    Cosmolike Core folder through $(COSMOLIKE_NAME), so the renamed case
    needs the link of that name in the build tree. It writes ROOTDIR into
    the file named by OBSERVED and links state.c and interface.cpp into
    cosmolike_<name>_interface.so.

    Arguments:
      root   = folder of the small checkout, created here
      broken = "compile" for a C++ error in desi, "load" for a desi library
               whose entry point has another name, "renamed" for a
               Cosmolike Core folder named renamed_core, or another value
               (None, "stage") for two good projects

    Side effects:
      writes the checkout below root.
    """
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
        (target / "local").mkdir()
        (target / "local/value.hpp").write_text("#define VALUE 1\n")
        (project / "scripts").mkdir()
        (project / "scripts" / ("compile_" + name + ".sh")).write_text(
            'cd "$ROOTDIR/projects/' + name + '/interface" || return 1\n'
            'make -f MakefileCosmolike clean || return 1\n'
            'make -f MakefileCosmolike all || return 1\n'
        )
        entry = module
        if "desi" == name and "load" == broken:
            entry = "unexpected"
        source = 'extern "C" void *PyInit_' + entry + '(void) { return 0; }\n'
        if "desi" == name and "compile" == broken:
            source = '#error "intentional build failure"\n'
        (target / "interface.cpp").write_text('#include "local/value.hpp"\n' + source)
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

    A separate Python process loads project_build.py with runpy, calls
    compile_projects() with jobs=1, the scratch folder and a small include
    dict, and exits with its status.

    With "stage", a link without a target in .local/include stops the copy
    of the headers. The status must be 99, no Makefile has run, and scratch
    is empty. In every other case these checks hold.

    - Both builds wrote the same ROOTDIR, a folder directly in scratch, so
      the two projects used one build tree.
    - scratch is empty at the end, so the tree was removed.
    - keep.o is still in each project folder, and no temporary library copy
      (.<library name>-<random>) is left.

    With "compile" or "load", the status is 1, the output holds the
    compiler's or the loader's message, and both old libraries keep the
    bytes "previous". After a compile error in desi, the library of lsst_y1
    is not installed either. After a missing desi entry point, both
    libraries were built and copied, and neither is renamed into place.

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
    script = """
import runpy
import sys
from pathlib import Path

driver = runpy.run_path(sys.argv[1])
root = Path.cwd()
status = driver["compile_projects"](
    root=root,
    projects=["lsst_y1", "desi"],
    jobs=1,
    scratch=Path(sys.argv[2]),
    includes={root / ".local/include": ".local/include"},
)
sys.exit(status)
"""
    # Without the make settings of the caller and the Conda compiler names,
    # the build uses cc and c++ from PATH and copies no system headers
    env = os.environ.copy()
    for key in ("MAKEFLAGS", "MAKEFILES", "C_COMPILER", "CXX_COMPILER", "BASH_ENV"):
        env.pop(key, None)
    env.update(
        HOME=str(tmp_path),
        CONDA_PREFIX=str(tmp_path / "prefix"),
        COSMOLIKE_NAME="renamed_core" if "renamed" == broken else "cosmolike_core",
        OBSERVED=str(log),
        CC="cc",
        CXX="c++",
        TMPDIR=str(tmp_path),
    )
    result = subprocess.run(
        args=[sys.executable, "-IB", "-c", script, str(DRIVER), str(scratch)],
        env=env,
        cwd=root,
        text=True,
        capture_output=True,
        timeout=120,
    )
    if "stage" == broken:
        assert 99 == result.returncode, result.stderr
        assert not log.exists()
        assert not list(scratch.iterdir())
        return
    success = broken in (None, "renamed")
    if not success:
        assert 1 == result.returncode
        if "compile" == broken:
            assert "intentional build failure" in result.stderr
        else:
            assert "PyInit_cosmolike_desi_interface" in result.stderr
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


def test_project_selection(tmp_path):
    """Check that an IGNORE key leaves its project out of the RAM build.

    Two projects have compile scripts, and IGNORE_COSMOLIKE_DESI_CODE=1 is
    set. survey_names() must return only lsst_y1. A helper that ignored the
    key would build a project that the user switched off.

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
import runpy
import sys
from pathlib import Path

driver = runpy.run_path(sys.argv[1])
assert ["lsst_y1"] == driver["survey_names"](root=Path.cwd())
"""
    subprocess.run(
        args=[sys.executable, "-IB", "-c", check, str(DRIVER)],
        cwd=tmp_path,
        env=env,
        check=True,
        timeout=15,
    )


def test_interrupt_cleanup(tmp_path):
    """Check that SIGTERM to the helper alone stops the build and removes the tree.

    The lsst_y1 Makefile of the small checkout runs worker.py in place of the
    compilers. The worker reports that it runs and then waits. On SIGTERM it
    waits a moment, writes last.o into the build folder, as a compiler that
    is stopping may still do, and exits. The test sends SIGTERM to the helper
    process alone, as kill does. The helper must pass the signal to the
    process group of the build, wait for the worker, and only then remove the
    tree.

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
    # The helper process installs interrupt() for SIGTERM, as main() does,
    # and builds lsst_y1 alone
    code = """
from pathlib import Path
import runpy
import signal
import sys

helper = runpy.run_path(sys.argv[1])
signal.signal(signal.SIGTERM, helper["interrupt"])
root = Path.cwd()
helper["compile_projects"](
    root=root,
    projects=["lsst_y1"],
    jobs=1,
    scratch=Path(sys.argv[2]),
    includes={root / ".local/include": ".local/include"},
)
"""
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "CONDA_PREFIX": str(tmp_path / "prefix"),
    }
    with subprocess.Popen(
        args=[sys.executable, "-IB", "-c", code, str(DRIVER), str(scratch)],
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
