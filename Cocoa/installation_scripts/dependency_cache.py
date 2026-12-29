"""Build, stage and remove a RAM cache of third-party Python bytecode on NFS or GPFS.

Python compiles each module it imports into bytecode and can keep that bytecode
in a .pyc file for the next import. In an installation on NFS or GPFS, the
shared file systems of many clusters (COCOA_NFS_INSTALL=1 marks both), Cocoa
never asks pip or Python to write new .pyc files into .local, and Python writes
them only into a Slurm job's private RAM folder. Files that a wheel ships, .pyc
files included, are part of the package and stay as installed. Compiled
libraries (.so files) are not bytecode and are not affected. Without the RAM
folder, every start compiles the .local packages again from their sources on
the shared file system. This helper keeps the bytecode of the stable
dependencies in one archive in .local and gives each Slurm job a private copy
in the RAM of each compute node.

The stable dependencies are Python's standard library, the installed
distributions named to build with their dependencies, and numba, llvmlite and
PyYAML. Editable distributions, CAMB, Cobaya, Cosmolike, the survey code and
test folders stay out: users edit them, and Python checks a .pyc only against
its source file's time and size, so an edit that keeps both would run
out-of-date bytecode.

Commands:
    build PACKAGE...   compile in RAM, pack, test and publish the archive; the
                       previous archive stays in use until the new one passes.
    stage --creator ID on a compute node, prepare the job's folder
                       /dev/shm/cocoa-pyc-<uid>-<job id>-<path key> from the
                       archive, or empty when the archive is missing or
                       damaged, and record ID as its creator.
    finish --creator ID on a compute node, remove the job's folder if ID made
                       it.

ID is a text unique to the activating shell. The path key is the first 16 hex
digits of the SHA-256 of the .local path, so two installations used in one
job get separate folders.

setup_pip_core_packages.sh runs build; the bytecode hook of flags_derived.sh
runs stage and finish. An expected failure prints "CoCoA bytecode cache
unavailable: <reason>" and exits with status 1. The cache holds bytecode
only: a caller can always continue without it, and Python then compiles from
source with the same results.
"""

import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
from pathlib import Path, PurePosixPath
import shutil
import stat
import signal
import sys
import tarfile
import tempfile
import time


# TAG and the magic number name the bytecode format of this Python. BASE is the
# Conda prefix and VENV the .local prefix, both as written (absolute, links not
# resolved), because Python names cache files after that written path.
# IDENTITY binds an archive to both prefixes and to this interpreter, so an
# archive made for another installation or Python is refused. DEFAULT is the
# archive pointer in .local. EDITABLE lists top-level names that never enter
# the archive. LIBRARIES are the two lib/pythonX.Y folders, and ROOTS the same
# folders without their leading "/", the form they take below a cache folder.
# LIMIT caps the archive's bytecode at 1 GiB. Every private folder name starts
# with PREFIX, which holds this user's id.
TAG = sys.implementation.cache_tag
LIB = Path("lib") / f"python{sys.version_info.major}.{sys.version_info.minor}"
BASE = Path(sys.base_prefix).absolute()
VENV = Path(sys.prefix).absolute()
DEFAULT = VENV / "dependency-bytecode.tar"
IDENTITY = [str(BASE), str(VENV), TAG, importlib.util.MAGIC_NUMBER.hex(), sys.version]
EDITABLE = {
    "camb", "cobaya", "cosmolike", "projects", "euclidemu2",
    "classy", "mgcamb", "bihalofit",
}
PAYLOAD = re.compile(r"\.bytecode-[A-Za-z0-9_]+-([0-9a-f]{64})\.tar")
LIBRARIES = (VENV / LIB, BASE / LIB)
ROOTS = tuple(PurePosixPath(folder.relative_to("/")) for folder in LIBRARIES)
LIMIT = 1024 * 1024 * 1024
RAM = Path("/dev/shm")
PREFIX = f"cocoa-pyc-{os.getuid()}-"


def approved(name):
    """Return True when name is a .pyc path that may enter or leave the archive.

    name is relative to a cache folder, in the layout of PYTHONPYCACHEPREFIX:
    the source's absolute path without its leading "/", ending in .<tag>.pyc.
    Accepted are files below the Conda prefix's standard library and below
    site-packages of either prefix, except EDITABLE names and editable
    installs. Absolute paths, "..", parts that are not Python identifiers and
    files of another Python version are refused, so an archive can never write
    outside its folder.

    Arguments:
      name = path relative to the cache folder, with "/" separators

    Returns:
      True when the path may be cached.
    """
    path = PurePosixPath(name)
    if path.is_absolute() or str(path) != name or ".." in path.parts:
        return False
    suffix = f".{TAG}.pyc"
    if not path.name.endswith(suffix):
        return False
    for root in ROOTS:
        if not path.is_relative_to(root) or path == root:
            continue
        parts = list(path.relative_to(root).parts)
        parts[-1] = parts[-1][:-len(suffix)]
        if not all(part.isidentifier() for part in parts[1:]):
            return False
        if parts[0] == "site-packages":
            if len(parts) < 2:
                return False
            if parts[1].lower() in EDITABLE:
                return False
            return not parts[1].startswith("__editable__")
        return root == ROOTS[1] and parts[0] in sys.stdlib_module_names
    return False


def check_ram():
    """Stop unless /dev/shm is a RAM file system (tmpfs) in this process's view.

    /proc/self/mountinfo lists one mount per line: field 5 is the mount point,
    and the first field after " - " is the file system type. A /dev/shm that is
    a plain folder on disk would not be private RAM.

    Raises:
      RuntimeError when no tmpfs is mounted at /dev/shm.
    """
    kind = None
    with open("/proc/self/mountinfo") as stream:
        for line in stream:
            if line.split()[4] == str(RAM):
                kind = line.split(" - ", 1)[1].split()[0]
    if "tmpfs" == kind and not RAM.is_symlink():
        return
    raise RuntimeError("No RAM-backed /dev/shm mount")


def available_ram(
    ram=RAM,  # tmpfs folder whose free space counts
    root=Path("/sys/fs/cgroup"),  # top of the cgroup v2 hierarchy
    membership=Path("/proc/self/cgroup"),  # list of this process's groups
):
    """Return the bytes that new files in /dev/shm may still use, minus a reserve.

    Files in /dev/shm use memory, so two kinds of limit apply.

    - The free space of the /dev/shm file system (tmpfs).
    - On cgroup v2, the limit of this process's control group and of each
      parent group up to the root. Slurm can enforce a job's memory through
      such a group. Each group leaves memory.max minus the memory charged to
      it.

    The charged memory is memory.current minus the clean file cache, which
    the kernel can drop when a program needs memory. In memory.stat, the
    clean file cache is active_file plus inactive_file, minus file_dirty and
    file_writeback.

    A missing or unreadable memory.stat, a malformed row, a value that is
    not an integer or a negative counter gives no credit for reclaimable
    memory. The group is then charged with all of memory.current. The credit
    is never larger than memory.current.

    A group without a numeric limit ("max"), an unreadable memory.max or
    memory.current, and cgroup v1 are skipped, so the value is an estimate.
    A group path with ".." (seen inside a cgroup namespace) is replaced by
    the root. 64 MiB stay in reserve for the processes of the job.

    Arguments:
      ram        = folder on the tmpfs whose free space counts, /dev/shm
      root       = top of the cgroup v2 hierarchy, /sys/fs/cgroup
      membership = file that lists the groups of this process,
                   /proc/self/cgroup

    Returns:
      the smallest limit found minus 64 MiB, never below 0.
    """
    free = shutil.disk_usage(ram).free
    for line in membership.read_text().splitlines():
        _, controllers, path = line.split(":", 2)
        if controllers:
            continue
        group = root / path.lstrip("/")
        if ".." in group.parts:
            group = root
        while group.is_relative_to(root):
            try:
                maximum = (group / "memory.max").read_text().strip()
                if maximum.isdigit():
                    used = int((group / "memory.current").read_text())
                    # clean = file cache that the kernel can drop. memory.stat
                    # counts pages by reclaim list, and tmpfs pages (also the
                    # files in /dev/shm) sit on the anonymous lists, so
                    # active_file and inactive_file leave them out. Dirty and
                    # writeback pages must reach the disk first and stay
                    # charged.
                    clean = 0
                    try:
                        entries = (group / "memory.stat").read_text().splitlines()
                        stats = dict(entry.split() for entry in entries)
                        inactive = int(stats.get("inactive_file", 0))
                        active = int(stats.get("active_file", 0))
                        dirty = int(stats.get("file_dirty", 0))
                        writing = int(stats.get("file_writeback", 0))
                        if 0 <= min(inactive, active, dirty, writing):
                            clean = inactive + active - dirty - writing
                    except (OSError, ValueError):
                        # No memory.stat, a malformed row or a value that is
                        # not an integer gives no credit
                        clean = 0
                    # The credit lies between 0 and used, because memory.stat
                    # and memory.current are read at different moments
                    charged = used - min(used, max(0, clean))
                    free = min(free, int(maximum) - charged)
            except OSError:
                pass
            if group == root:
                break
            group = group.parent
    return max(0, free - 64 * 1024 * 1024)


def interrupted(
    signum,  # signal number
    frame,   # interrupted Python frame
):
    """Turn SIGTERM or SIGHUP into SystemExit, so that cleanup code runs.

    main() installs this handler for build only. Without it, these signals end
    Python at once and skip every finally block. Raising SystemExit instead
    unwinds the stack: the temporary files in /dev/shm are removed, and so are
    the owner file and the lock folder .local/.cocoa-cache-publisher. The
    previous archive stays in use. The exit status, 128 + signum, is the one a
    shell reports for a process ended by that signal. Ctrl-C raises
    KeyboardInterrupt, which unwinds the same way. SIGKILL cannot be caught,
    so a forced kill can leave the lock behind.

    Arguments:
      signum = number of the signal received
      frame  = the Python frame that was running (not used)

    Raises:
      SystemExit, always.
    """
    raise SystemExit(128 + signum)


def compile_packages(
    directory,  # temporary cache folder
    pins,  # package requirements
    include_stdlib=True,  # include Python and common dependencies
):
    """Compile the sources of the named distributions into directory.

    Nothing is imported: the file lists come from the installed package
    records (importlib.metadata), so a build never loads TensorFlow or torch.
    Each pin, a requirement string such as "numpy==1.26.3", must be installed
    in .local or in the Conda prefix at a matching version, or the build stops.
    Dependencies are followed through the records and added when present.
    Editable and Cocoa-owned distributions, folders named test or tests, links
    and paths that approved() refuses are skipped. Each file is compiled with
    py_compile into the path that PYTHONPYCACHEPREFIX uses, with timestamp
    checks; a missing or invalid source file is skipped with a message.

    Arguments:
      directory      = empty private folder in /dev/shm for the .pyc files
      pins           = requirement strings of the packages to cache
      include_stdlib = also compile the standard library, numba, llvmlite
                       and PyYAML

    Raises:
      PackageNotFoundError (an ImportError) or ValueError when a named package
      is missing, has another version or sits outside .local and Conda;
      ValueError when no file could be compiled; RuntimeError when less than
      32 MiB of RAM is left before a batch of 128 files.

    Side effects:
      writes .pyc files below directory; prints to standard error.
    """
    import importlib.metadata as metadata
    import py_compile
    from concurrent.futures import ThreadPoolExecutor
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    roots = [VENV / LIB / "site-packages", BASE / LIB / "site-packages"]
    paths = set()
    seen = set()
    # queue holds (requirement, direct, extras) triples. direct marks a pin
    # from the command line, which must be installed; a dependency may be
    # absent. extras are the extras requested from the distribution whose
    # record listed the requirement: a marker such as extra == "gpu" is
    # tested against them, so an optional dependency enters only when asked.
    queue = [(Requirement(pin), True, set()) for pin in pins]
    if include_stdlib:
        for name in ("numba", "llvmlite", "PyYAML"):
            queue.append((Requirement(name), False, set()))
        for name in sys.stdlib_module_names:
            single = BASE / LIB / (name + ".py")
            if single.is_file():
                paths.add(single)
            folder = BASE / LIB / name
            if folder.is_dir() and not folder.is_symlink():
                paths.update(folder.rglob("*.py"))
    while queue:
        req, direct, extras = queue.pop()
        key = canonicalize_name(req.name)
        if key in EDITABLE:
            continue
        if req.marker:
            choices = extras | {""}
            if not any(req.marker.evaluate({"extra": x}) for x in choices):
                continue
        try:
            dist = metadata.distribution(req.name)
        except metadata.PackageNotFoundError:
            if direct:
                raise
            continue
        if direct and req.specifier:
            if not req.specifier.contains(dist.version, prereleases=True):
                raise ValueError(f"{req} resolved to {dist.version}")
        # A distribution is followed once per set of extras: pkg and
        # pkg[gpu] can pull in different dependencies.
        selection = (key, frozenset(req.extras))
        if selection in seen:
            continue
        seen.add(selection)
        source_info = json.loads(dist.read_text("direct_url.json") or "{}")
        if source_info.get("dir_info", {}).get("editable"):
            continue
        parent = Path(dist.locate_file("")).absolute()
        # Use the written root even when the package record names the folder
        # through a link, so cache paths match the ones Python looks up
        for root in roots:
            if parent == root or parent.resolve() == root.resolve():
                parent = root
                break
        if parent not in roots:
            if direct:
                raise ValueError(f"unexpected installation path for {key}: {parent}")
            continue
        for f in dist.files or ():
            if f.suffix != ".py" or f.is_absolute() or ".." in f.parts:
                continue
            if not all(part.isidentifier() for part in f.with_suffix("").parts):
                continue
            paths.add(parent / f)
        for item in dist.requires or ():
            queue.append((Requirement(item), False, req.extras))
    if not pins or not paths:
        raise ValueError("missing package list or Python sources")

    # canonical = each library folder with its links resolved
    canonical = {root: root.resolve() for root in LIBRARIES}

    # compile_one returns 1 for a written file and 0 for a skipped one, so the
    # sum below counts the written files
    def compile_one(path):
        """Compile one source file into directory and report whether it was written.

        Skipped are files in test or tests folders, files outside the two
        library folders or reached through a link, paths that approved()
        refuses and sources that fail to compile.

        Arguments:
          path = absolute path of one .py file from the package records

        Returns:
          1 when the .pyc file was written, 0 when the file was skipped.
        """
        # CPython mirrors the lexical path in PYTHONPYCACHEPREFIX, even when
        # the Conda environment itself is reached through a symbolic link.
        for root in LIBRARIES:
            if path.is_relative_to(root):
                relative = path.relative_to(root)
                if "test" in relative.parts or "tests" in relative.parts:
                    return 0
                if path.resolve() != canonical[root] / relative:
                    return 0
                break
        else:
            return 0
        # The source's absolute path below directory, ending in .<tag>.pyc:
        # the place where Python looks when PYTHONPYCACHEPREFIX=directory
        output = directory / path.relative_to("/").with_suffix("." + TAG + ".pyc")
        if not approved(output.relative_to(directory).as_posix()):
            return 0
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            py_compile.compile(
                file=str(path),
                cfile=str(output),
                doraise=True,
                invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
            )
        except (FileNotFoundError, py_compile.PyCompileError) as exc:
            print(f"Skipping Python source {path}: {exc}", file=sys.stderr)
            return 0
        return 1
    # Up to four threads compile batches of 128 files. The RAM left is checked
    # before each batch, so a full /dev/shm stops the build with a message.
    workers = min(4, len(os.sched_getaffinity(0)))
    count = 0
    ordered = sorted(paths)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0, len(ordered), 128):
            if available_ram() < 32 * 1024 * 1024:
                raise RuntimeError("insufficient memory to compile bytecode")
            count += sum(pool.map(compile_one, ordered[start:start + 128]))
    print(f"compiled {count} files from {len(seen)} selections", file=sys.stderr)
    if not count:
        raise ValueError("no cacheable modules")


def member(
    archive,  # open tar file
    name,  # member path
    data,  # bytes to store
):
    """Add one in-memory file to archive under name, readable by its owner only.

    Arguments:
      archive = an open tarfile.TarFile in write mode
      name    = path inside the archive
      data    = the file's bytes
    """
    item = tarfile.TarInfo(name=name)
    item.size = len(data)
    item.mode = 0o600
    archive.addfile(item, io.BytesIO(data))


def pack(
    directory,  # private directory to pack
    destination,  # archive pointer
):
    """Pack the .pyc files of directory into a private archive, test it, publish it.

    The archive is written in /dev/shm first, with a manifest (IDENTITY and the
    SHA-256 of every file), flushed, synced and unpacked once into a
    temporary folder in /dev/shm by extract(), which runs every check that a
    reader runs. Only then does publish() copy it into .local. If any step
    fails, the previous archive stays in use; the private copy is removed
    either way.

    Each .pyc file is deleted from directory as soon as it is in the archive,
    so the memory of the compiled files is released while the archive grows.

    Arguments:
      directory   = temporary folder of .pyc files, deleted as they are packed
      destination = path of the archive pointer, .local/dependency-bytecode.tar

    Raises:
      ValueError when a file is not bytecode of this Python, the total exceeds
      LIMIT or nothing qualifies; any error of extract() or publish().
    """
    total = 0
    digests = {}
    fd, temp_name = tempfile.mkstemp(dir=RAM, prefix=PREFIX)
    pending = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            with tarfile.open(fileobj=stream, mode="w:gz", compresslevel=1) as archive:
                for path in sorted(directory.rglob("*.pyc")):
                    name = path.relative_to(directory).as_posix()
                    if not approved(name) or path.is_symlink():
                        continue
                    data = path.read_bytes()
                    if not data.startswith(importlib.util.MAGIC_NUMBER):
                        raise ValueError(f"Wrong bytecode version in {name}")
                    total += len(data)
                    if total > LIMIT:
                        raise ValueError("cache exceeds limit")
                    digests[name] = hashlib.sha256(data).hexdigest()
                    member(archive=archive, name=name, data=data)
                    path.unlink()
                if not digests:
                    raise ValueError("no eligible bytecode")
                manifest = json.dumps([IDENTITY, digests]).encode()
                member(archive=archive, name="manifest.json", data=manifest)
            stream.flush()
            os.fsync(stream.fileno())
        with tempfile.TemporaryDirectory(dir=RAM, prefix=PREFIX) as test:
            extract(source=pending, directory=Path(test))
        publish(pending=pending, destination=destination)
        print(
            f"published {destination} {len(digests)} files {total} bytes",
            file=sys.stderr,
        )
    finally:
        pending.unlink(missing_ok=True)


def publish(
    pending,  # verified RAM copy
    destination,  # archive pointer
):
    """Copy the tested archive into .local and switch the pointer to it in one step.

    The archive is copied to a new file next to the pointer, flushed, synced,
    read back and compared with the private copy's SHA-256, then renamed to a
    name that carries that checksum (.bytecode-<random>-<sha256>.tar). The
    pointer, the link dependency-bytecode.tar, then moves to the new file with
    one rename, and the previous archive file is removed. A reader that
    resolves the pointer after the move reads the new file. A reader that read
    the previous name just before the move can find that file gone; fetch()
    then reads the pointer once more.

    An existing pointer must be a link owned by this user to a name of that
    form; anything else stops the publish. A failed step leaves the previous
    pointer and archive in place.

    Arguments:
      pending     = the tested private archive in /dev/shm
      destination = path of the pointer

    Raises:
      ValueError for a foreign pointer, a file in the pointer's place, or a
      copy whose checksum differs.
    """
    with pending.open("rb") as data:
        digest = hashlib.file_digest(data, "sha256").hexdigest()
    old = None
    if destination.is_symlink():
        old_name = os.readlink(destination)
        if destination.lstat().st_uid != os.getuid() or not PAYLOAD.fullmatch(old_name):
            raise ValueError("foreign cache pointer")
        old = destination.with_name(old_name)
    elif destination.exists():
        raise ValueError("refusing to replace a file that is not a cache pointer")
    fd, name = tempfile.mkstemp(dir=destination.parent, prefix=".bytecode-")
    upload = Path(name)
    pointer = upload.with_suffix(".link")
    final = upload.with_name(upload.name + "-" + digest + ".tar")
    try:
        with os.fdopen(fd, "wb") as file, pending.open("rb") as data:
            shutil.copyfileobj(data, file, 1024 * 1024)
            file.flush()
            os.fsync(file.fileno())
        with upload.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != digest:
                raise ValueError("upload did not match the private copy")
        os.replace(upload, final)
        pointer.symlink_to(final.name)
        os.replace(pointer, destination)
        if old is not None:
            try:
                info = old.lstat()
                if stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid():
                    old.unlink(missing_ok=True)
            except FileNotFoundError:
                pass
    finally:
        upload.unlink(missing_ok=True)
        pointer.unlink(missing_ok=True)


def fetch(
    source,  # archive pointer
    local,  # destination in RAM
):
    """Copy the archive that the pointer names into local, checking it on the way.

    The pointer is read without following it, and the file it names is opened
    once, so a publish during the copy cannot mix two versions. When a publish
    removed that file between the two steps, the pointer is read once more.
    The target name carries the SHA-256 that the copy must match. The pointer
    and the archive must belong to this user, and available_ram() must hold
    three times the archive's size.

    Arguments:
      source = path of the pointer
      local  = new private file in /dev/shm for the copy

    Raises:
      PermissionError for a pointer or archive of another user; ValueError for
      a bad name, a size above the limit, too little RAM, a short read or a
      checksum mismatch; FileNotFoundError when the pointer is missing, or
      when the archive it names is missing on both reads.
    """
    for attempt in range(2):
        # O_PATH with O_NOFOLLOW opens the pointer link itself, so the name read
        # below and the ownership check refer to the same link
        link = os.open(source, os.O_PATH | os.O_NOFOLLOW)
        try:
            info = os.fstat(link)
            if not stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid():
                raise PermissionError("expected a cache pointer owned by this user")
            name = os.readlink("", dir_fd=link)
        finally:
            os.close(link)
        match = PAYLOAD.fullmatch(name)
        if not match:
            raise ValueError("invalid cache name")
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        try:
            fd = os.open(source.with_name(name), flags)
            break
        except FileNotFoundError:
            if attempt:
                raise
    with os.fdopen(fd, "rb") as data, local.open("xb") as output:
        # A group-writable umask must not turn the verified RAM copy into
        # a group-writable executable cache.
        os.fchmod(output.fileno(), 0o600)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise PermissionError("invalid archive owner")
        if info.st_size > LIMIT + 128 * 1024 * 1024 or 3 * info.st_size > available_ram():
            raise ValueError("insufficient space or oversized archive")
        digest = hashlib.sha256()
        remaining = info.st_size
        while remaining:
            part = data.read(min(remaining, 1024 * 1024))
            if not part:
                raise ValueError("incomplete archive")
            digest.update(part)
            output.write(part)
            remaining -= len(part)
        if data.read(1) or digest.hexdigest() != match.group(1):
            raise ValueError("archive checksum mismatch")


def extract(
    source,  # verified archive in RAM
    directory,  # private destination folder
):
    """Unpack the archive into directory, checking every member first.

    Each member must be a regular file of at most 32 MiB that approved()
    accepts and that starts with this Python's magic number. The manifest must
    come last and match IDENTITY and the SHA-256 of every file. Links, devices,
    "..", duplicates and an archive larger than available_ram() are refused,
    and extraction stops when less than 32 MiB of RAM is left. Files are
    created in "x" mode, so nothing that exists is overwritten, inside folders
    that only this user can open (0700).

    Arguments:
      source    = archive file, owned by this user and not writable by others
      directory = private folder that receives the files

    Returns:
      the number of files written.

    Raises:
      PermissionError or ValueError when a check fails; RuntimeError when RAM
      runs short; tarfile.TarError for a damaged archive.
    """
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        private = not info.st_mode & 0o022
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or not private:
            raise PermissionError("archive must be private to its owner")
        if info.st_size > LIMIT + 128 * 1024 * 1024 or info.st_size > available_ram():
            raise ValueError("insufficient space or oversized archive")
        found = {}
        total = 0
        manifest = None
        with tarfile.open(fileobj=stream, mode="r|*", bufsize=1024 * 1024) as archive:
            for item in archive:
                valid_size = 0 < item.size <= 32 * 1024 * 1024
                if manifest is not None or not item.isreg() or not valid_size:
                    raise ValueError("invalid cache member")
                if item.name == "manifest.json":
                    manifest = json.loads(archive.extractfile(item).read())
                    continue
                if not approved(item.name) or item.name in found:
                    raise ValueError(f"Invalid cache member {item.name}")
                total += item.size
                if 0 == len(found) % 128 and available_ram() < 32 * 1024 * 1024:
                    raise RuntimeError("insufficient memory for cache extraction")
                if total > LIMIT or item.size + 1048576 > shutil.disk_usage(RAM).free:
                    raise ValueError("archive too large")
                data = archive.extractfile(item).read()
                correct_version = data.startswith(importlib.util.MAGIC_NUMBER)
                if len(data) != item.size or not correct_version:
                    raise ValueError(f"Invalid cache member {item.name}")
                path = directory / item.name
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with path.open("xb") as output:
                    output.write(data)
                found[item.name] = hashlib.sha256(data).hexdigest()
        if not found or manifest != [IDENTITY, found]:
            raise ValueError("cache contents, interpreter or installation changed")
    return len(found)


def job_directory():
    """Return the folder of this job and installation on this node.

    The path key is the first 16 hex digits of the SHA-256 of the .local path
    as written; flags_derived.sh computes the same key. Two installations used
    in one job therefore get separate folders. The path is the same on every
    node of the job, so one PYTHONPYCACHEPREFIX serves all ranks, and each
    node keeps its own copy in its own RAM.

    Raises:
      RuntimeError outside a Slurm step on the current node (SLURM_JOB_ID not
      a number, or SLURMD_NODENAME naming another host).
    """
    job = os.environ.get("SLURM_JOB_ID", "")
    node = os.environ.get("SLURMD_NODENAME", "")
    host = os.uname().nodename.split(".")[0]
    if not job.isdigit() or not node or node.split(".")[0] != host:
        raise RuntimeError("expected a Slurm compute step on the current node")
    key = hashlib.sha256(os.fsencode(VENV)).hexdigest()[:16]
    return RAM / (PREFIX + job + "-" + key)


def ready(directory):
    """Return True when directory is this job's prepared folder, False when absent.

    Arguments:
      directory = the job's folder from job_directory()

    Raises:
      PermissionError when the path is a link, or a folder of another user,
      with group or other permissions, or prepared for another installation.
    """
    if directory.is_symlink():
        raise PermissionError("cache directory is a symbolic link")
    if not directory.exists():
        return False
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or
            info.st_mode & 0o077 or (directory / ".owner").read_text() != str(VENV)):
        raise PermissionError("unexpected cache owner or installation")
    return True


def stage(
    source,  # archive pointer
    creator,  # identifier of the activating shell
):
    """Prepare this job's bytecode folder on this node, once, and record who made it.

    Reuses the folder when it is already prepared for this installation and
    prints "reuse". Otherwise unpacks the archive into a pending folder; when
    the archive is missing or damaged, the folder starts empty instead, and
    Python fills it on first import. Either way the folder appears under its
    final name with one rename, so a rank never sees a half-filled folder, and
    the line printed then contains "ready". When another start wins that
    rename, this call reuses its folder.

    creator, written to .creator, names the shell that made the folder. Only
    finish with the same creator removes it, so a second start in the same job
    never removes a folder that the first one's workers still read.

    Arguments:
      source  = path of the archive pointer
      creator = unique text for the calling shell (job id, process id, random)
    """
    final = job_directory()
    if ready(final):
        print(os.uname().nodename, "reuse", final)
        return
    start = time.monotonic()
    stage_dir = Path(tempfile.mkdtemp(prefix=final.name + ".pending-", dir=RAM))
    try:
        try:
            local = stage_dir / ".incoming"
            fetch(source=source, local=local)
            count = extract(source=local, directory=stage_dir)
            local.unlink()
        except (OSError, ValueError, RuntimeError, tarfile.TarError) as exc:
            print(
                f"{os.uname().nodename} cache unavailable ({exc}). "
                "Building on first import. When the checkout is idle, run "
                "source installation_scripts/setup_pip_core_packages.sh "
                "to refresh the archive.",
                file=sys.stderr,
            )
            shutil.rmtree(stage_dir)
            stage_dir = Path(tempfile.mkdtemp(prefix=final.name + ".empty-", dir=RAM))
            count = 0
        (stage_dir / ".owner").write_text(str(VENV))
        (stage_dir / ".creator").write_text(creator)
        try:
            os.rename(stage_dir, final)
        except OSError:
            if not ready(final):
                raise
            print(os.uname().nodename, "reuse", final)
            return
        elapsed = round(time.monotonic() - start, 3)
        print(os.uname().nodename, "ready", final, count, "files", elapsed, "s")
    finally:
        if stage_dir.exists():
            shutil.rmtree(stage_dir)


def finish(creator):
    """Remove this job's bytecode folder on this node, if creator made it.

    Does nothing when the folder does not exist, or when another shell made it.
    The shell that prepared the folder runs finish once per node from its EXIT
    trap, after its workers end; stop_cocoa.sh never does, because other
    shells and ranks of the job may still read the folder. A forced kill, a
    time limit or a cancellation can end that shell before the trap runs, and
    the folder can then stay in the node's memory.

    Arguments:
      creator = the text that the matching stage call recorded
    """
    directory = job_directory()
    if ready(directory):
        if creator != (directory / ".creator").read_text():
            return
        shutil.rmtree(directory)
        print(os.uname().nodename, "removed", directory)


def main():
    """Read the command and run it; build holds a lock folder while it works.

    The lock, .local/.cocoa-cache-publisher, is a folder that mkdir creates for
    one process only, so two builds never publish at the same time. Its owner
    file names the host, process, job and start time, so a user can see which
    build holds it. The lock is removed when the build ends, also after an
    error, SIGTERM or SIGHUP (see interrupted()). A forced kill (SIGKILL) can
    leave it behind.

    stage and finish take --creator, a text unique to the calling shell. stage
    writes it into the job's folder, and finish removes the folder only when
    given the same text, so one shell never removes a folder that another
    shell made.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("build", "stage"):
        command = commands.add_parser(action)
        command.add_argument("--archive", type=Path, default=DEFAULT)
        if action == "build":
            command.add_argument("packages", nargs="+")
        if "stage" == action:
            command.add_argument("--creator", required=True)
    end = commands.add_parser("finish")
    end.add_argument("--creator", required=True)
    args = parser.parse_args()
    check_ram()
    if args.action == "build":
        signal.signal(signal.SIGTERM, interrupted)
        signal.signal(signal.SIGHUP, interrupted)
        lock = args.archive.with_name(".cocoa-cache-publisher")
        try:
            lock.mkdir(mode=0o700)
        except FileExistsError:
            raise RuntimeError(f"Check {lock}/owner before removing a stale lock")
        owner = lock / "owner"
        try:
            job = os.getenv("SLURM_JOB_ID", "interactive")
            owner.write_text(f"{os.uname().nodename} {os.getpid()} {job} {time.time()}\n")
            with tempfile.TemporaryDirectory(dir=RAM, prefix=PREFIX) as path:
                compile_packages(directory=Path(path), pins=args.packages)
                pack(directory=Path(path), destination=args.archive)
        finally:
            owner.unlink(missing_ok=True)
            lock.rmdir()
    elif args.action == "stage":
        stage(source=args.archive, creator=args.creator)
    elif args.action == "finish":
        finish(creator=args.creator)


# An expected failure prints one line and exits with status 1, so the calling
# script can go on without the cache.
if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, ImportError, tarfile.TarError) as exc:
        sys.exit(f"CoCoA bytecode cache unavailable: {exc}")
