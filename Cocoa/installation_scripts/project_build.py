"""Build the Cosmolike project libraries in a temporary folder in RAM on NFS or GPFS.

Each Cosmolike project, for example lsst_y1, compiles one Python extension,
projects/lsst_y1/interface/cosmolike_lsst_y1_interface.so. Its build reads the
Cosmolike Core sources and many headers and writes object files (.o). On NFS
or GPFS, the shared file systems of many clusters (COCOA_NFS_INSTALL=1 marks
both), compile_all_projects.sh runs this helper before it would build each
project in its own folder. The build tree below is a private temporary folder
in /dev/shm, a file system in memory.

The steps of one run:

1. Make one build tree for the whole run.
2. Copy the inputs that all projects share into it once. These are the
   headers in .local/include (Armadillo among them), the Conda, NumPy and
   pybind11 headers, the compiler's own header folders when the compilers
   come from Conda, and the Cosmolike Core sources. No compiled object is
   copied or shared.
3. For each project, copy its interface folder without build outputs, its
   own headers included, and its compile script into a clean folder of its
   own. No compiler has run yet.
4. Run each project's compile script in its folder. Each library therefore
   keeps its own copy of the Cosmolike state.
5. Copy each finished .so to a temporary name beside its destination and
   compare the SHA-256 digests.
6. Remove the build tree. Load each copy in a separate Python process and
   look up its PyInit_ entry point.
7. Rename each copy over its destination.

Programs and installed libraries (.local/bin, .local/lib and the Conda
environment) stay where they are installed. The build tree holds only the
inputs and the files that the builds write.

Each rename replaces one library in one step. The set of libraries is not
replaced as a unit, so a failure during step 7 can leave some libraries new
and others old. A failure in steps 1 to 6 leaves every installed library
unchanged. The installation must be idle while the helper runs, because the
installed libraries change.

A problem in steps 1 to 3, such as a header that cannot be copied or a
compiler probe that fails, selects the ordinary build, because nothing is
compiled yet. A failure in steps 4 to 6 stops the build, and its message
says that the previous libraries were kept. The wrong Python, and an
interface folder or installed library that is a link, stop the build before
step 1, so the link and its target stay unchanged.

The build tree is separate from the Python bytecode folders of
dependency_cache.py and from their cleanup at the end of a Slurm job.

Exit status:
    0   the libraries are installed, or no project is enabled
    99  the RAM build cannot run here, or a step before any compilation
        failed. The reason goes to standard error, and
        compile_all_projects.sh then builds each project in its own folder.
    1   a build or a check failed

compile_all_projects.sh runs it with the .local Python of the active
checkout:

    ${PYTHON3} -IB installation_scripts/project_build.py
"""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import time


# The projects that this helper builds. Each name maps to its own IGNORE and
# _NAME keys in survey_names(). A project folder with a compile script but a
# name outside this list makes main() fall back to the ordinary build.
PROJECTS = (
    "lsst_y1",
    "desi",
    "lssty1xdesi",
    "des_y3",
    "des_y6",
    "des_3pcf",
    "roman_real",
    "roman_fourier",
    "roman_kl",
    "des_cluster",
    "desy1xplanck",
)


def interrupt(
    signum,  # termination signal
    frame,  # interrupted Python frame
):
    """Turn SIGTERM or SIGHUP into SystemExit, so that cleanup code runs.

    main() installs this handler before the build starts. Without it, these
    signals end Python at once and skip every finally block. Raising
    SystemExit instead unwinds the stack. build() then stops the process
    group of the running compile script, and the finally blocks try to
    remove the build tree in /dev/shm and the temporary copies beside the
    libraries. The exit status,
    128 + signum, is the one a shell reports for a process ended by that
    signal. SIGKILL cannot be caught, so a forced kill can leave both behind.

    Arguments:
      signum = number of the signal received
      frame  = the Python frame that was running (not used)

    Raises:
      SystemExit, always.
    """
    raise SystemExit(128 + signum)


def valid_path(path):
    """Refuse a path with a character other than letters, digits and /_.+-.

    compile_projects() writes paths into Make rules such as
    $(subst old,new,...) and into the include variables of the compilers. A
    space, a comma, a colon or a $ would split or change those rules, so such
    a path selects the ordinary build.

    Arguments:
      path = a folder path, as a Path or a string

    Raises:
      ValueError when the path holds another character.
    """
    if not re.fullmatch(r"[/a-zA-Z0-9_.+-]+", str(path)):
        raise ValueError(f"Unsupported character in Make path {path}")


def copy_tree(
    source,  # input directory
    target,  # private copy
    workers,  # bounded file copy pool
):
    """Copy the regular files below source into target, with a pool of threads.

    The copy holds build inputs only. Folders named .git, __pycache__, .build
    or *.dSYM, and .so, .dylib, .o, .d and .pyc files, are skipped. A link to
    a folder, a file that is not regular and a
    link to a file outside source stop the copy, so the build reads no file
    from outside the copy. A link to a file inside source becomes a plain
    file. source itself may be a link, because it is resolved first. A
    folder that cannot be listed also stops the copy (fail_walk()).

    Arguments:
      source  = folder to copy
      target  = new folder in the build tree
      workers = ThreadPoolExecutor that copies the files of each folder

    Raises:
      ValueError for a folder link, a file that is not regular or a link to
      a file outside source, and OSError from listing or copying.

    Side effects:
      writes the copy below target and prints the number of files copied.
    """
    source = source.resolve(strict=True)
    count = 0
    for base, dirs, files in os.walk(source, onerror=fail_walk):
        parent = Path(base)
        dest = target / parent.relative_to(source)
        dest.mkdir(parents=True, exist_ok=True)
        for name in dirs.copy():
            if name in (".git", "__pycache__", ".build") or name.endswith(".dSYM"):
                dirs.remove(name)
            elif (parent / name).is_symlink():
                raise ValueError(f"Unexpected directory link {parent / name}")

        def copy_one(name):
            """Copy one file of the folder that os.walk is listing.

            Arguments:
              name = file name inside that folder

            Returns:
              1 when the file was copied, 0 for a skipped build output.

            Raises:
              ValueError for a file that is not regular or a link to a file
              outside source.
            """
            item = parent / name
            if item.suffix in (".so", ".dylib", ".o", ".d", ".pyc"):
                return 0
            if not item.is_file():
                raise ValueError(f"Not a regular build input {item}")
            if item.is_symlink() and not item.resolve().is_relative_to(source):
                raise ValueError(f"External build input {item}")
            shutil.copyfile(src=item, dst=dest / name)
            return 1

        count += sum(workers.map(copy_one, files))
    print(f"Staged {count} files from {source}", flush=True)


def fail_walk(error):
    """Raise the error that os.walk reports, so a folder that cannot be listed stops.

    os.walk skips a folder that it cannot list unless its onerror function
    raises.

    Arguments:
      error = the OSError that os.walk passes

    Raises:
      that OSError, always.
    """
    raise error


def header_paths(
    root,  # installed Cocoa directory
    conda,  # active Conda environment
    work,  # private build directory
):
    """Map the header folders that every project build reads to their copies.

    The four folders are .local/include (Armadillo and the other libraries
    that Cocoa compiles), the include folder of the Conda environment, and the
    headers of NumPy and pybind11. The function imports NumPy and pybind11 to
    find their folders.

    Arguments:
      root  = the installed Cocoa folder
      conda = the active Conda environment (CONDA_PREFIX)
      work  = the build tree

    Returns:
      dict from each installed folder to its folder in the build tree.
    """
    import numpy
    import pybind11

    return {
        root / ".local/include": work / ".local/include",
        conda / "include": work / "conda/include",
        Path(numpy.get_include()): work / "numpy/include",
        Path(pybind11.get_include()): work / "pybind/include",
    }


def stage_common(
    root,  # installed Cocoa directory
    work,  # private build directory
    includes,  # include paths and their copies
    workers,  # bounded file copy pool
):
    """Copy the inputs that all project builds share into the build tree, once.

    The Cosmolike Core folder is external_modules/code/<COSMOLIKE_NAME>,
    cosmolike_core by default. The build tree names the copy cosmolike_core
    and, for another name, adds a link of that name to it, so a Makefile that
    names $(COSMOLIKE_NAME) finds the copy. The copy holds its folders
    cosmolike, cfastpt and log.c, its BiHalofit headers of theory/bihalofit,
    SIMDe, every folder of includes, and .local/lib/libspdlog.a when it
    exists. A project Makefile names that static library below ROOTDIR, so
    the build tree needs its own copy. In an installed Cocoa,
    external_modules/code/cosmolike, cfastpt and log.c are links into the
    Cosmolike Core folder. The copy keeps the same links, so the project
    Makefiles find the same paths. No compiled object enters the build tree,
    and each project compiles its own.

    Arguments:
      root     = the installed Cocoa folder
      work     = the build tree
      includes = dict from installed include folders to their copies
      workers  = ThreadPoolExecutor for copy_tree()

    Raises:
      ValueError for a COSMOLIKE_NAME that holds a character other than
      letters, digits and _.+-, or that starts with one of .+-, or when
      external_modules/code/<name> is not the same folder as
      <Cosmolike Core folder>/<name>, and any error of copy_tree().

    Side effects:
      writes below <build tree>/external_modules/code, the include copies and
      <build tree>/.local/lib.
    """
    src = root / "external_modules/code"
    dst = work / "external_modules/code"
    folder = os.environ.get("COSMOLIKE_NAME") or "cosmolike_core"
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.+-]*", folder):
        raise ValueError(f"Unexpected Cosmolike Core folder name {folder}")
    core = src / folder
    for name in ("cosmolike", "cfastpt", "log.c"):
        origin = src / name
        canonical = core / name
        if not origin.samefile(canonical):
            raise ValueError(f"Unexpected core alias {origin}")
        copy_tree(
            source=canonical,
            target=dst / "cosmolike_core" / name,
            workers=workers,
        )
        (dst / name).symlink_to(Path("cosmolike_core") / name, target_is_directory=True)
    if "cosmolike_core" != folder:
        (dst / folder).symlink_to("cosmolike_core", target_is_directory=True)
    theory = Path("cosmolike_core/theory/bihalofit")
    for header in (core / "theory/bihalofit").glob("*.h"):
        (dst / theory).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src=header, dst=dst / theory / header.name)
    copy_tree(
        source=src / "simde/simde",
        target=dst / "simde/simde",
        workers=workers,
    )
    for original, staged in includes.items():
        copy_tree(
            source=original,
            target=staged,
            workers=workers,
        )
    static = Path(".local/lib/libspdlog.a")
    if (root / static).is_file():
        (work / static).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src=root / static, dst=work / static)


def compiler_paths(
    compiler,  # C or C++ driver
    language,  # GCC language selector
    env,  # environment for the compiler
    explicit=False,  # test the staged include list
):
    """Return the folders where the compiler searches for #include <...> files.

    Runs the compiler on an empty input with -E -v. It prints its search list
    on standard error, between "#include <...> search starts here:" and "End
    of search list.". LC_ALL=C keeps that text in English. With explicit,
    -nostdinc removes the built-in folders, so only the folders named by the
    include variables of env remain.

    Arguments:
      compiler = path of the C or C++ compiler driver
      language = "c" or "c++", passed to -x
      env      = environment for the compiler run
      explicit = True to add -nostdinc

    Returns:
      list of resolved Path objects, in search order.

    Raises:
      ValueError when the output holds no search list, and
      subprocess.CalledProcessError or subprocess.TimeoutExpired when the
      compiler fails or runs longer than 90 seconds.
    """
    flags = [compiler, "-E", "-v", "-x", language]
    if explicit:
        flags.append("-nostdinc")
    result = subprocess.run(
        args=flags + ["-"],
        input="",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        env=dict(env, LC_ALL="C"),
        check=True,
        timeout=90,
    )
    start = "#include <...> search starts here:"
    end = "End of search list."
    if start not in result.stderr or end not in result.stderr:
        raise ValueError(f"Cannot inspect the header search order for {compiler}")
    paths = result.stderr.split(start, 1)[1].split(end, 1)[0]
    return [Path(line.strip()).resolve() for line in paths.splitlines() if line.strip()]


def system_headers(
    conda,  # installed toolchain
    work,  # temporary directory
    includes,  # paths staged once for both languages
):
    """Add the built-in header folders of the compilers to includes when possible.

    The C and C++ compilers (C_COMPILER and CXX_COMPILER) search some header
    folders that no -I flag names, such as the C++ standard library headers.
    When both compilers and all those folders lie in the Conda environment,
    compared through resolved paths so that a prefix reached through a link
    counts too, each folder not yet inside a copied folder is added to
    includes, below <build tree>/conda. The builds then read those headers
    from the copies.
    The probe runs without CPATH, C_INCLUDE_PATH and CPLUS_INCLUDE_PATH, so it
    lists only the built-in folders.

    When a compiler is missing or outside Conda, or a folder lies outside
    Conda, the function returns an empty dict and leaves includes unchanged.
    The builds then read the system headers from their installed folders.

    Arguments:
      conda    = the active Conda environment (CONDA_PREFIX)
      work     = the build tree
      includes = dict from installed include folders to their copies,
                 changed in place

    Returns:
      dict from "C_COMPILER" and "CXX_COMPILER" to the built-in folders of
      each compiler, or an empty dict.

    Side effects:
      adds entries to includes and runs each compiler once.
    """
    paths = {}
    prefix = conda.resolve()
    probe = os.environ.copy()
    for key in ("CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH"):
        probe.pop(key, None)
    for key, lang in (("C_COMPILER", "c"), ("CXX_COMPILER", "c++")):
        compiler = os.environ.get(key, "")
        executable = Path(compiler)
        if not executable.is_file() or not executable.resolve().is_relative_to(prefix):
            return {}
        found = compiler_paths(
            compiler=compiler,
            language=lang,
            env=probe,
        )
        if not found or any(not p.is_relative_to(prefix) for p in found):
            return {}
        paths[key] = found
    for group in paths.values():
        for path in sorted(group):
            if not any(path.is_relative_to(base.resolve()) for base in includes):
                includes[path] = work / "conda" / path.relative_to(prefix)
    return paths


def set_compiler_paths(
    env,  # job environment
    includes,  # original and temporary include folders
    defaults,  # paths from the compiler
):
    """Point the include variables at the copied system headers and check the order.

    For each compiler in defaults, C_INCLUDE_PATH (C) or CPLUS_INCLUDE_PATH
    (C++) in env receives the copies of its built-in folders, in the
    compiler's own order, after any non-empty value the variable holds. The
    function then asks the compiler for its search list twice, once with the
    environment of the caller and once with env and -nostdinc. The copies in
    the second list are mapped back to their installed folders and resolved,
    so a folder reached through a link compares equal, and the two lists
    must agree. A difference could make a build read another header
    than the ordinary build reads, so it stops the build.

    Arguments:
      env      = environment of the project builds, changed in place
      includes = dict from installed include folders to their copies
      defaults = dict from system_headers(), empty when nothing was copied

    Raises:
      ValueError when a search order differs, and any error of
      compiler_paths().

    Side effects:
      sets C_INCLUDE_PATH and CPLUS_INCLUDE_PATH in env and runs each
      compiler twice.
    """
    for key, paths in defaults.items():
        variable = "C_INCLUDE_PATH" if "C_COMPILER" == key else "CPLUS_INCLUDE_PATH"
        lang = "c" if "C_COMPILER" == key else "c++"
        additions = []
        for path in paths:
            for old, new in includes.items():
                if path.is_relative_to(old):
                    additions.append(str(new / path.relative_to(old)))
                    break
        if env.get(variable):
            additions.insert(0, env[variable])
        env[variable] = os.pathsep.join(additions)
        original = compiler_paths(
            compiler=env[key],
            language=lang,
            env=os.environ,
        )
        staged = compiler_paths(
            compiler=env[key],
            language=lang,
            env=env,
            explicit=True,
        )
        normalized = []
        for path in staged:
            for old, new in includes.items():
                if path.is_relative_to(new):
                    path = old / path.relative_to(new)
                    break
            normalized.append(path.resolve())
        if original != normalized:
            raise ValueError(f"The {lang} header search order changed in RAM")


def make_paths(
    root,  # installed Cocoa directory
    work,  # private build directory
    includes,  # include paths and their copies
    defaults=False,  # compiler include paths
):
    """Write the Make rules that point the include folders at the build tree.

    Each project build runs with ROOTDIR set to the build tree, so the project
    Makefile finds the copied sources and headers. The rules then make these
    changes.

    - They replace each installed include folder by its copy in CPPFLAGS,
      CFLAGS and CXXFLAGS. This also covers folders that a Makefile adds
      itself, such as the output of python3 -m pybind11 --includes.
    - With defaults, they add -nostdinc to CFLAGS and CXXFLAGS. The compilers
      then read their system headers only from the copies named in
      C_INCLUDE_PATH and CPLUS_INCLUDE_PATH (set_compiler_paths()).
    - On Linux, -ffile-prefix-map maps the build tree back to the Cocoa
      folder and each include copy back to its installed folder. The file
      names that the compiler stores, in __FILE__ and in debug information,
      therefore name the installed files.
    - They change <build tree>/.local/lib back to the installed .local/lib
      in LDFLAGS. The linker search path and the run-time search path (rpath)
      of each library therefore name the installed libraries.

    The MakefileCosmolike of each project folder in the build tree includes
    the project's own Makefile first and these rules last (stage_project()).

    Arguments:
      root     = the installed Cocoa folder
      work     = the build tree
      includes = dict from installed include folders to their copies
      defaults = dict from system_headers(), and a non-empty dict adds
                 -nostdinc

    Returns:
      the path of the rules file, <build tree>/staged-paths.mk.

    Side effects:
      writes that file.
    """
    rules = []
    for key in ("CPPFLAGS", "CFLAGS", "CXXFLAGS"):
        expr = "$(" + key + ")"
        for old, new in includes.items():
            expr = f"$(subst {old},{new},{expr})"
        rules.append(f"override {key} := {expr}")
    if defaults:
        rules.append("override CFLAGS += -nostdinc")
        rules.append("override CXXFLAGS += -nostdinc")
    if "linux" == sys.platform:
        for key in ("CFLAGS", "CXXFLAGS"):
            rules.append(f"override {key} += -ffile-prefix-map={work}={root}")
            for old, new in includes.items():
                rules.append(f"override {key} += -ffile-prefix-map={new}={old}")
    rules.append(
        f"override LDFLAGS := $(subst {work}/.local/lib,{root}/.local/lib,$(LDFLAGS))"
    )
    path = work / "staged-paths.mk"
    path.write_text("\n".join(rules) + "\n")
    return path


def environment(
    root,  # installed Cocoa directory
    work,  # private build directory
    includes,  # include paths and their copies
):
    """Return the environment of the project builds.

    It starts from the caller's environment and changes these entries.

    - ROOTDIR names the build tree, so each compile script and Makefile reads
      the copies.
    - TMPDIR, TMP and TEMP name <build tree>/tmp, so the temporary files of
      the compilers stay in the tree.
    - PATH starts with the installed .local/bin, and LD_LIBRARY_PATH with the
      installed .local/lib and the Conda lib folder, so programs and shared
      libraries come from their installed places.
    - CPATH, C_INCLUDE_PATH, CPLUS_INCLUDE_PATH and GLOBAL_PACKAGES_INCLUDE
      name the copies of the include folders.
    - PYTHONDONTWRITEBYTECODE=1 keeps Python from writing .pyc files, and
      PYTHONPYCACHEPREFIX is removed.
    - COCOA_NFS_INSTALL is removed, so the bytecode hook of flags_derived.sh,
      which build() sources, does nothing.
    - CDPATH is removed, so cd in the scripts goes only to the folder named.

    It also copies installation_scripts/flags_check.sh into the tree, because
    every compile script sources that file below ROOTDIR.

    Arguments:
      root     = the installed Cocoa folder
      work     = the build tree
      includes = dict from installed include folders to their copies

    Returns:
      dict of environment variables.

    Side effects:
      creates <build tree>/tmp and <build tree>/installation_scripts.
    """
    env = os.environ.copy()
    env.pop("COCOA_NFS_INSTALL", None)
    env.pop("PYTHONPYCACHEPREFIX", None)
    env.pop("CDPATH", None)
    env.update(
        ROOTDIR=str(work),
        TMPDIR=str(work / "tmp"),
        TMP=str(work / "tmp"),
        TEMP=str(work / "tmp"),
        PYTHONDONTWRITEBYTECODE="1",
        PATH=str(root / ".local/bin") + os.pathsep + env["PATH"],
        LD_LIBRARY_PATH=os.pathsep.join([
            str(root / ".local/lib"),
            str(Path(env["CONDA_PREFIX"]) / "lib"),
            env.get("LD_LIBRARY_PATH", ""),
        ]).rstrip(os.pathsep),
    )
    (work / "tmp").mkdir()
    (work / "installation_scripts").mkdir()
    check = Path("installation_scripts/flags_check.sh")
    shutil.copyfile(src=root / check, dst=work / check)
    include_keys = (
        "CPATH",
        "C_INCLUDE_PATH",
        "CPLUS_INCLUDE_PATH",
        "GLOBAL_PACKAGES_INCLUDE",
    )
    for key in include_keys:
        if key in env:
            value = env[key]
            for old, new in includes.items():
                value = value.replace(str(old), str(new))
            env[key] = value
    return env


def check_output(path):
    """Refuse a destination that is a link or exists as anything but a file.

    A library is replaced by renaming a new file over it. A rename over a
    link would replace the link and leave the file it names unchanged, and a
    folder cannot be replaced this way.

    Arguments:
      path = destination of one library

    Raises:
      ValueError for a link or a path that is not a regular file.
    """
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"Refusing to replace {path}")


def project_dir(
    root,  # installed Cocoa directory
    project,  # survey folder name
):
    """Return the interface folder of a known project and refuse a redirected one.

    The folder must be projects/<project>/interface itself, with no link on
    the way, because the finished library is renamed into it.

    Arguments:
      root    = the installed Cocoa folder
      project = project name, one of PROJECTS

    Returns:
      Path of the folder.

    Raises:
      ValueError for a name outside PROJECTS or a folder reached through a
      link, and FileNotFoundError when the folder does not exist.
    """
    if project not in PROJECTS:
        raise ValueError(f"Unknown survey {project}")
    target = root / "projects" / project / "interface"
    if target.resolve(strict=True) != target:
        raise ValueError(f"Refusing a redirected survey directory {target}")
    return target


def survey_names(root):
    """Return the enabled projects that have a compile script.

    A project is a folder of projects/ other than example, not a link, with
    scripts/compile_<name>.sh. The function skips a project whose
    IGNORE_COSMOLIKE_<KEY>_CODE is set, where <KEY> is the name in upper case
    (DESXPLANCK for desy1xplanck). The helper builds a project only under its
    default folder name. When <KEY>_NAME (DESXPLANCK_GIT_NAME for
    desy1xplanck) names another folder, the function raises ValueError, and
    main() falls back to the ordinary build.

    Arguments:
      root = the installed Cocoa folder

    Returns:
      list of project names, in the order of the folder listing.

    Raises:
      ValueError for a project name outside PROJECTS or a renamed project
      folder.
    """
    names = []
    for folder in (root / "projects").iterdir():
        name = folder.name
        if "example" == name or folder.is_symlink() or not folder.is_dir():
            continue
        if not (folder / "scripts" / f"compile_{name}.sh").is_file():
            continue
        if name not in PROJECTS:
            raise ValueError(f"Unrecognized project script for {name}")
        key = name.upper()
        if "desy1xplanck" == name:
            key = "DESXPLANCK"
        if os.environ.get(f"IGNORE_COSMOLIKE_{key}_CODE"):
            continue
        folder_key = key + "_NAME"
        if "desy1xplanck" == name:
            folder_key = "DESXPLANCK_GIT_NAME"
        if os.environ.get(folder_key, name) != name:
            raise ValueError(f"Custom project path in {folder_key}")
        names.append(name)
    return names


def stage_project(
    root,  # installed Cocoa directory
    work,  # private build directory
    project,  # survey folder name
    paths,  # Make definitions for paths
    workers,  # bounded file copy pool
):
    """Make the clean build folder of one project in the build tree.

    Copies the project's interface folder into the new folder
    <build tree>/projects/<project>/interface with copy_tree(), so the
    project's own headers come along and no build output of an earlier build
    does. Every project therefore compiles from its sources. The copied
    MakefileCosmolike moves one level up, to ../project.mk. A new
    MakefileCosmolike sets PYTHON to the installed .local/bin/python,
    includes ../project.mk and then the rules file of make_paths(). The
    project's compile script, copied next to the folder, runs make -f
    MakefileCosmolike as usual.

    Arguments:
      root    = the installed Cocoa folder
      work    = the build tree
      project = project name, one of PROJECTS
      paths   = path of the rules file from make_paths()
      workers = ThreadPoolExecutor for copy_tree()

    Returns:
      Path of the project's build folder.

    Raises:
      the errors of project_dir() and copy_tree().

    Side effects:
      writes the copy, project.mk and the compile script below
      <build tree>/projects/<project>.
    """
    source = project_dir(root=root, project=project)
    private = work / "projects" / project / "interface"
    copy_tree(
        source=source,
        target=private,
        workers=workers,
    )
    (private / "MakefileCosmolike").rename(private.parent / "project.mk")
    makefile = (
        f"override PYTHON := {root}/.local/bin/python\n"
        "include ../project.mk\n"
        f"include {paths}\n"
    )
    (private / "MakefileCosmolike").write_text(makefile)
    script = source.parent / "scripts" / f"compile_{project}.sh"
    shutil.copyfile(src=script, dst=private.parent / script.name)
    return private


def build(
    root,  # installed Cocoa directory
    work,  # private build directory
    env,  # build environment
    project,  # survey folder name
    private,  # project build folder
):
    """Compile one project in the build tree with its own compile script.

    stage_project() has copied scripts/compile_<project>.sh next to the build
    folder. A new bash without profile or rc files first sources
    flags_derived.sh --functions-only, which defines the shell helpers that
    compile scripts call (ptop, pbottom, cdroot, fail_script_msg and others),
    and then sources the copy. The script therefore runs unchanged, with
    ROOTDIR naming the build tree. The script runs in a new process group of
    the same session, so it can still write to /dev/tty. The shell ignores
    SIGTTOU, so a terminal set to stop background writers (stty tostop) does
    not stop it.

    When the helper is interrupted (SIGTERM, SIGHUP or Ctrl-C), also when
    only the helper gets the signal, it sends SIGTERM and SIGCONT to that
    group. SIGCONT wakes a stopped process, so that it can act on SIGTERM.
    The helper then waits up to three seconds until no process of the group
    is left, sends SIGKILL only to a group that is still there, and waits for
    the shell. Only then do the finally blocks try to remove the build tree.

    The library it writes,
    cosmolike_<project>_interface.so, must be a regular file that is not
    empty.

    Arguments:
      root    = the installed Cocoa folder
      work    = the build tree
      env     = environment from environment()
      project = project name, one of PROJECTS
      private = the project's build folder from stage_project()

    Returns:
      Path of the finished library in the build tree.

    Raises:
      subprocess.CalledProcessError when the compile script fails, and
      RuntimeError when the library is missing, a link or empty.
    """
    local_script = private.parent / f"compile_{project}.sh"
    functions = root / "installation_scripts/flags_derived.sh"
    command = [
        "bash",
        "--noprofile",
        "--norc",
        "-c",
        "trap '' TTOU; " + 'source "$1" --functions-only && source "$2"',
        "bash",
        str(functions),
        str(local_script),
    ]
    with subprocess.Popen(
        args=command,
        cwd=work,
        env=env,
        process_group=0,
    ) as process:
        try:
            status = process.wait()
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                os.killpg(process.pid, signal.SIGCONT)
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline:
                    process.poll()
                    os.killpg(process.pid, 0)
                    time.sleep(0.02)
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)
            raise
    if status:
        raise subprocess.CalledProcessError(returncode=status, cmd=command)
    output = private / f"cosmolike_{project}_interface.so"
    if output.is_symlink() or not output.is_file() or not output.stat().st_size:
        raise RuntimeError(f"Expected a compiled extension at {output}")
    return output


def digest(path):
    """Return the SHA-256 digest of a file.

    Arguments:
      path = file to read

    Returns:
      the digest, 32 bytes.
    """
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").digest()


def prepare_upload(
    built,  # compiled extension
    final,  # destination in the project
):
    """Copy a finished library beside its destination and check the copy.

    The copy gets a hidden name, .<library name>-<random>, in the destination
    folder. The later rename then stays on one file system and replaces the
    library in one step. The copy keeps the permission bits of the built
    file, is flushed to disk and must have the same SHA-256 digest as the
    built file. Any failure removes the copy.

    Arguments:
      built = library in the build tree
      final = path of the installed library

    Returns:
      Path of the verified copy.

    Raises:
      ValueError from check_output(), RuntimeError when the digests differ,
      and OSError from the copy.

    Side effects:
      writes the copy next to final.
    """
    check_output(final)
    expected = digest(built)
    fd, name = tempfile.mkstemp(dir=final.parent, prefix="." + final.name + "-")
    pending = Path(name)
    try:
        with os.fdopen(fd, "wb") as output:
            with built.open("rb") as stream:
                shutil.copyfileobj(
                    fsrc=stream,
                    fdst=output,
                    length=1024 * 1024,
                )
            output.flush()
            os.fchmod(output.fileno(), built.stat().st_mode & 0o777)
            os.fsync(output.fileno())
        if digest(pending) != expected:
            raise RuntimeError(f"Copy failed verification for {final}")
        return pending
    except BaseException:
        pending.unlink(missing_ok=True)
        raise


def verify_extension(
    python,  # installed Python interpreter
    pending,  # verified temporary copy
    final,  # destination in the project
):
    """Load a library copy in a new Python process and look up its entry point.

    The installed Python runs with -IB and loads the file with
    ctypes.PyDLL, which also loads the shared libraries it links. It then
    looks up PyInit_<module>, the function that Python calls when it imports
    the extension. The module name comes from the destination, for example
    cosmolike_lsst_y1_interface, because the copy has another file name. A
    separate process keeps a library that fails or crashes on loading away
    from the helper. compile_projects() calls this after it removes the build
    tree, so a copy that still needs a file of the tree fails to load.

    Arguments:
      python  = the installed .local/bin/python
      pending = verified copy from prepare_upload()
      final   = path of the installed library

    Raises:
      subprocess.CalledProcessError when loading fails or the entry point is
      missing, and subprocess.TimeoutExpired after 600 seconds.
    """
    code = (
        "import ctypes, sys; "
        "lib = ctypes.PyDLL(sys.argv[1]); "
        "getattr(lib, 'PyInit_' + sys.argv[2])"
    )
    subprocess.run(
        args=[str(python), "-IB", "-c", code, str(pending), final.stem],
        check=True,
        timeout=600,
    )


def compile_projects(
    root,  # installed Cocoa directory
    projects,  # enabled survey names
    jobs,  # parallel make jobs
    scratch,  # temporary file system
    includes=None,  # include paths and their copies
    output=None,  # separate directory for isolated checks
):
    """Build the given projects in one build tree, then install each library.

    The steps are those of the module docstring. The destinations and the job
    count are checked first, and a failure there stops the build. Every
    project folder is copied before the first compile script runs. Up to
    that point, any error, an unset CONDA_PREFIX among them, prints the
    reason and returns 99, the ordinary build. Each include folder is mapped
    under its written and its resolved path, so the Make rules and the
    compiler search lists match either form. The projects then build one
    after another, each in its own folder, which is removed once its library
    is copied out. A failure from then on and before the first rename raises
    RuntimeError, whose message adds that the previous libraries were kept
    and do not contain the user's changes.
    The libraries are loaded only after the whole tree is gone, and renamed
    into place only when every one loads. Each rename replaces one library in
    one step, so a failure during the renames can leave earlier libraries new
    and later ones old. Every copy that was not renamed is removed at the end.

    Arguments:
      root     = the installed Cocoa folder (ROOTDIR, resolved)
      projects = names of the projects to build, each in PROJECTS, no repeats
      jobs     = number of parallel jobs, at least 1. It sets the copy
                 threads, at most 8, and MNT, which the compile scripts
                 pass to make -j.
      scratch  = folder that holds the build tree, /dev/shm in main()
      includes = dict from installed include folders to paths relative to
                 the build tree. None selects header_paths(), which imports
                 NumPy and pybind11.
      output   = folder that receives every library in place of the project
                 interface folders, or None for those folders

    Returns:
      0 when the libraries are installed, 99 when a step before the first
      compilation failed.

    Raises:
      ValueError for jobs below 1, repeated names or an unsafe destination,
      RuntimeError for a failed build, copy or load, and the error of a
      failed rename as it is.

    Side effects:
      creates and removes the build tree below scratch, writes copies beside
      the libraries, replaces the libraries, and prints one line per copied
      folder and per installed library.
    """
    uploads = {}
    if 1 > jobs or len(projects) != len(set(projects)):
        raise ValueError("Expected at least one compiler job and distinct project names.")
    targets = {}
    for project in projects:
        directory = project_dir(root=root, project=project)
        if output is not None:
            directory = output
        targets[project] = directory / f"cosmolike_{project}_interface.so"
        check_output(targets[project])
    started = False
    publishing = False
    try:
        if not os.environ.get("CONDA_PREFIX"):
            raise ValueError("CONDA_PREFIX is not set")
        conda = Path(os.environ["CONDA_PREFIX"])
        valid_path(root)
        valid_path(conda)
        with tempfile.TemporaryDirectory(prefix="cocoa-build-", dir=scratch) as path:
            work = Path(path).resolve()
            valid_path(work)
            if includes is None:
                includes = header_paths(
                    root=root,
                    conda=conda,
                    work=work,
                )
            else:
                includes = {key: work / value for key, value in includes.items()}
            defaults = system_headers(
                conda=conda,
                work=work,
                includes=includes,
            )
            for old in includes:
                valid_path(old)
            with ThreadPoolExecutor(max_workers=min(jobs, 8)) as workers:
                stage_common(
                    root=root,
                    work=work,
                    includes=includes,
                    workers=workers,
                )
            for source, staged_path in list(includes.items()):
                resolved = source.resolve()
                valid_path(resolved)
                includes.setdefault(resolved, staged_path)
            env = environment(
                root=root,
                work=work,
                includes=includes,
            )
            env["MNT"] = str(jobs)
            set_compiler_paths(
                env=env,
                includes=includes,
                defaults=defaults,
            )
            paths = make_paths(
                root=root,
                work=work,
                includes=includes,
                defaults=defaults,
            )
            staged = {}
            with ThreadPoolExecutor(max_workers=min(jobs, 8)) as workers:
                for project in targets:
                    staged[project] = stage_project(
                        root=root,
                        work=work,
                        project=project,
                        paths=paths,
                        workers=workers,
                    )
            started = True
            for project, final in targets.items():
                built = build(
                    root=root,
                    work=work,
                    env=env,
                    project=project,
                    private=staged[project],
                )
                uploads[final] = prepare_upload(built=built, final=final)
                shutil.rmtree(built.parent)
        for final, pending in uploads.items():
            verify_extension(
                python=root / ".local/bin/python",
                pending=pending,
                final=final,
            )
        for final, pending in uploads.items():
            check_output(final)
            publishing = True
            os.replace(pending, final)
            print(f"Installed {final}")
        return 0
    except (ValueError, RuntimeError, ImportError, OSError,
            subprocess.SubprocessError) as error:
        if not started:
            print(f"Using the ordinary project build ({error}).", file=sys.stderr)
            return 99
        if publishing:
            raise
        raise RuntimeError(
            f"{error}. The previous libraries were kept and do not contain your changes."
        ) from error
    finally:
        for pending in uploads.values():
            pending.unlink(missing_ok=True)


def main():
    """Choose the build route, then build the enabled projects in RAM.

    Returns 99, the ordinary build, outside Linux or without
    COCOA_NFS_INSTALL=1. It also returns 99 when /dev/shm is not a file system
    in memory, when less than 1 GiB is left for temporary files
    (available_ram() of dependency_cache.py), or when survey_names() refuses
    a project, and then prints the reason to standard error. These checks
    run before any file is copied. Otherwise main() returns the status of
    compile_projects(), 0 or 99, and 0 when no project is enabled. MNT gives
    the number of jobs, and a value that is not a positive whole number
    counts as 1. A failure
    that compile_projects() raises reaches the end of this file, which exits
    with status 1.

    The Python that runs this file must be the .local Python of the checkout
    in ROOTDIR, because the builds use that Python and its packages.

    Returns:
      99 or 0, the exit status.

    Raises:
      RuntimeError for another Python, and the errors of compile_projects().

    Side effects:
      installs interrupt() for SIGTERM and SIGHUP before the build, and those
      of compile_projects().
    """
    if "linux" != sys.platform or "1" != os.environ.get("COCOA_NFS_INSTALL"):
        return 99
    root = Path(os.environ["ROOTDIR"]).resolve()
    if Path(sys.prefix).resolve() != (root / ".local").resolve():
        raise RuntimeError("Use the active checkout's .local/bin/python.")
    try:
        cache = runpy.run_path(str(root / "installation_scripts/dependency_cache.py"))
        cache["check_ram"]()
        scratch = cache["RAM"]
        if 1024**3 > cache["available_ram"]():
            raise RuntimeError("Less than 1 GiB of memory available for temporary files")
        projects = survey_names(root)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Using the ordinary project build ({error}).", file=sys.stderr)
        return 99
    if projects:
        print("CoCoA is building project libraries in RAM.", flush=True)
        count = os.environ.get("MNT", "")
        if not re.fullmatch(r"[1-9][0-9]*", count):
            count = "1"
        for signum in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, interrupt)
        return compile_projects(
            root=root,
            projects=projects,
            jobs=int(count),
            scratch=scratch,
        )
    return 0


# A build failure prints one line with its reason and exits with status 1, so
# compile_all_projects.sh stops with an error instead of falling back.
if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, ImportError, OSError,
            subprocess.SubprocessError) as error:
        sys.exit(f"RAM build failed: {error}")
