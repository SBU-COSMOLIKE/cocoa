"""Create and remove the symbolic links that expose Cocoa's packages to Cobaya.

A symbolic link is a small file system entry that points to another path:
opening the link opens its target. Cobaya finds a likelihood or theory given by
name inside cobaya/cobaya/likelihoods and cobaya/cobaya/theories. Cocoa therefore
links each enabled likelihood and theory package there, even before it is
installed, and links the Cosmolike Core folders cfastpt, cosmolike and log.c
into external_modules/code. It also links the interface, data, likelihood and
theory folders of every project into external_modules/code,
external_modules/data and the two Cobaya folders. For the project lsst_y1:

    cobaya/cobaya/likelihoods/lsst_y1 -> <Cocoa folder>/projects/lsst_y1/likelihood

Several terminals and jobs can use one checkout at the same time, so every link
follows two rules:

- Start creates only a missing link and leaves a correct one in place, so a
  running program never sees a link disappear.
- Stop removes a link only when its name and target match a managed layout.
  It leaves other links and real files alone, and lists the links it kept.

A path that holds something else stops start with an error that names it. The
helper refuses to run when ROOTDIR names another checkout. external_modules/code
and external_modules/data may themselves be links, for example to a larger disk.

start_cocoa.sh, stop_cocoa.sh and the project helpers call it as

    python -IBS managed_links.py start|stop external|projects|all

-I ignores the user's PYTHON* variables and user site folder, -B writes no .pyc
file and -S skips the site module, so the helper behaves the same in every
shell.
"""

import argparse
import os
from pathlib import Path
import sys


# Absolute paths make a link independent of the working directory from which
# Python is started. ROOT must identify the same checkout as the active shell.
ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "external_modules/code"
DATA = ROOT / "external_modules/data"
LIKE = ROOT / "cobaya/cobaya/likelihoods"
THEORY = ROOT / "cobaya/cobaya/theories"
PROJECTS = ROOT / "projects"

# A direct theory link can point to an older clone name. Keep the names
# here so the start and cleanup rules always describe the same packages.
DIRECT_THEORY_PACKAGES = (
    ("FASTPT_WRAPPER_NAME", "fastpt", "PyFAST-PT", "IGNORE_FASTPT_CODE"),
    ("BFMT_NAME", "bfmt", "baryon_suppression", "IGNORE_BFMT_CODE"),
)
DIRECT_LINKS = {THEORY / package[1] for package in DIRECT_THEORY_PACKAGES}
PROJECT_FOLDERS = (
    (CODE, "interface"),
    (DATA, "data"),
    (LIKE, "likelihood"),
    (THEORY, "theory"),
)


def component(
    key,  # package folder option in set_installation_options.sh
    default,  # folder used when the option is empty or unset
):
    """Return the folder name that a NAME key sets, or its default.

    The NAME keys of set_installation_options.sh (COSMOLIKE_NAME, BFMT_NAME, ...)
    let a user clone a package under another folder name. The value must be one
    plain folder name, so a key can never move a link target out of its parent
    folder: "my_bfmt" is accepted, "../bfmt" and "a/b" are refused.

    Arguments:
      key     = name of the environment variable, for example "BFMT_NAME"
      default = folder name used when the variable is unset or empty

    Returns:
      the folder name, a str.

    Raises:
      ValueError when the name is ".", ".." or contains a path separator.
    """
    name = os.environ.get(key) or default
    if name in (".", "..") or Path(name).name != name:
        raise ValueError(
            f"Invalid {key}={name!r}. Expected one folder name. "
            "Remove path separators, . or .. in set_installation_options.sh."
        )
    return name


def external_links():
    """Yield one (link, target, enabled) triple per package link.

    These are the links outside the projects: Cosmolike Core, the ACT, LiPoP and
    Simons Observatory likelihoods, CosmoPower, the EMULTRF emulators, FAST-PT,
    bfmt, axionHMcode and BiHalofit. The values are read from the environment
    when the generator runs, so they follow the options of the current shell.

    The link name of axionHMcode is AXION_HMCODE_NAME itself. After that key
    changes, neither the old link's name nor its target matches the options, so
    stop cannot tell it from a link that Cocoa did not make: it keeps the link
    and lists it.

    Yields:
      (link, target, enabled): the link path, the absolute path it must point
      to, and False when the package's IGNORE key is set. axionHMcode is
      enabled only when INSTALL_AXIE_CAMB_V2 is set.
    """
    core = CODE / component(key="COSMOLIKE_NAME", default="cosmolike_core")
    core_enabled = not os.environ.get("IGNORE_COSMOLIKE_CODE")
    for name in (
        "cfastpt",
        "cosmolike",
        "log.c",
    ):
        yield CODE / name, core / name, core_enabled

    for key, name in (
        ("ACTDR6_CMBONLY_NAME", "act_dr6_cmbonly"),
        ("ACTDR6_MFLIKE_NAME", "act_dr6_mflike"),
    ):
        path = CODE / component(key=key, default=name) / name
        yield LIKE / name, path, not os.environ.get("IGNORE_ACTDR6_CODE")
    for key, name in (
        ("PL2020_HILLIPOP_NAME", "planck_2020_hillipop"),
        ("PL2020_LOLLIPOP_NAME", "planck_2020_lollipop"),
    ):
        path = CODE / component(key=key, default=name) / name
        yield LIKE / name, path, not os.environ.get("IGNORE_LIPOP_LIKELIHOOD_CODE")

    so = CODE / component(key="SO_MFLIKE_NAME", default="mflike") / "mflike"
    enabled = not os.environ.get("IGNORE_SIMONS_OBSERVATORY_LIKELIHOOD_CODE")
    # Simons Observatory uses the same source for a likelihood and a theory.
    for parent in (LIKE, THEORY):
        yield parent / "mflike", so, enabled

    emulators = CODE / "emulators"
    soliket = emulators / component(key="COSMOPOWER_SOLIKET_NAME", default="soliket")
    enabled = not os.environ.get("IGNORE_COSMOPOWER_CODE")
    yield THEORY / "cosmopower", soliket / "soliket/cosmopower", enabled

    emultrf = emulators / component(key="EMULTRF_NAME", default="emultrf")
    for name in (
        "emulcmb",
        "emulbaosn",
        "emultheta",
        "emulrdrag",
        "emul_cosmic_shear",
        "emul_ggl",
        "emul_wtheta",
        "emulmps",
    ):
        yield THEORY / name, emultrf / name, not os.environ.get("IGNORE_EMULTRF_CODE")

    for (
        key,
        name,
        target,
        ignore,
    ) in DIRECT_THEORY_PACKAGES:
        source = CODE / component(key=key, default=target)
        yield THEORY / name, source, not os.environ.get(ignore)

    axion = component(key="AXION_HMCODE_NAME", default="axionHMcode")
    yield THEORY / axion, CODE / axion, bool(os.environ.get("INSTALL_AXIE_CAMB_V2"))
    enabled = core_enabled and not os.environ.get("IGNORE_BIHALOFIT_CODE")
    yield THEORY / "bihalofit", core / "theory/bihalofit", enabled


def project_names():
    """Collect installed projects without entering redirected folders.

    The example is a template. A hidden tool folder, such as .pytest_cache, must
    not become a project name or a new ignore rule.

    Returns:
      The set of project folder names.
    """
    names = set()
    for entry in PROJECTS.iterdir():
        if entry.name.startswith(".") or "example" == entry.name:
            continue
        if not entry.is_symlink() and entry.is_dir():
            names.add(entry.name)
    return names


def project_links(clean):
    """Yield one (link, target, True) triple per project folder link.

    Each folder in projects/ (except example and hidden folders) can have four
    linked folders: interface into external_modules/code, data into
    external_modules/data, likelihood into cobaya/cobaya/likelihoods and theory
    into cobaya/cobaya/theories. At start, only folders that exist are linked.
    At stop, scan the receiving folders for project links that outlived their
    project. Skip names reserved for external packages. The target check
    keeps links that do not point into projects/<name>/.

    Arguments:
      clean = True at stop, False at start

    Yields:
      (link, target, True): the link path, the project folder it must point to,
      and True, because projects have no IGNORE key.
    """
    projects = project_names()
    # BACCO has its own Bash entry points. The survey test exercises them
    # separately, so a project-only sweep must not claim that link.
    reserved = {THEORY / "bacco_bispectrum"}
    if clean:
        for item in external_links():
            reserved.add(item[0])
    for parent, part in PROJECT_FOLDERS:
        names = projects.copy()
        if clean and parent.is_dir():
            # The name may have outlived the project. Never mistake links
            # handled by the external package code for deleted projects.
            for entry in parent.iterdir():
                if entry in reserved or "example" == entry.name:
                    continue
                if entry.is_symlink():
                    names.add(entry.name)
        for name in sorted(names):
            if clean and parent / name in reserved:
                continue
            source = PROJECTS / name / part
            if clean or source.is_dir():
                yield parent / name, source, True


def owned_target(
    link,  # path at which CoCoA expects the symlink
    target,  # expected absolute source path in this checkout
):
    """Decide whether stop may remove link: True when it points to a managed target.

    The exact expected target is accepted. A previous package folder is accepted
    too, so stop still removes a link made under an earlier NAME key: below
    external_modules/code, the folder that a NAME key sets may differ (below
    external_modules/code/emulators, the folder after "emulators"), and every
    other part of the path must match. A target with one part below
    external_modules/code is accepted only for the links of
    DIRECT_THEORY_PACKAGES.

    A link whose own name follows a NAME key (axionHMcode, through
    AXION_HMCODE_NAME) is not recognized after that key changes: stop keeps it
    and lists it, because a same-name link to a same-name folder may also be a
    link that the user made. Running plain stop with the old value still active
    removes it.

    Arguments:
      link   = path of an existing symbolic link
      target = absolute path that the current options expect

    Returns:
      True when stop may remove the link, False otherwise.
    """
    old = Path(os.readlink(link))
    if old == target:
        return True
    if not target.is_relative_to(CODE) or not old.is_relative_to(CODE):
        return False
    before = old.relative_to(CODE).parts
    after = target.relative_to(CODE).parts
    if len(before) != len(after) or ".." in before:
        return False
    if 1 == len(before):
        return link in DIRECT_LINKS
    # Only the clone name can vary. Emulator clones have an extra parent.
    index = 1 if "emulators" == after[0] else 0
    return (len(before) > index + 1 and before[:index] == after[:index]
            and before[index + 1:] == after[index + 1:])


def apply_link(
    link,  # path at which CoCoA expects the symlink
    target,  # expected absolute source path in this checkout
    enabled,  # whether the selected options enable the package
    clean,  # whether this is a cleanup rather than a start
):
    """Create a missing link at start, or remove a managed link at stop.

    Start leaves a correct link alone, also one that another start created a
    moment earlier, and fails on a path that holds anything else. It links an
    enabled package even before the package is installed, so a package set up
    after start is visible at once. For a disabled package it only reports a
    link that is still there. Stop removes the link only when owned_target
    accepts its target.

    Arguments:
      link    = path where the link lives
      target  = absolute path that the link must point to
      enabled = False when the options disable the package
      clean   = True at stop, False at start

    Raises:
      ValueError when the folder holding the link is reached through a link
      (external_modules/code and external_modules/data excepted), or when start
      finds the path taken by a file, a folder or a link to another target.

    Side effects:
      creates or removes link; prints notes to standard error.
    """
    if link.parent not in (DATA, CODE) and link.parent.resolve() != link.parent:
        raise ValueError(
            f"Refusing to change {link}: {link.parent} resolves to "
            f"{link.parent.resolve()}. Use a Cobaya folder inside this checkout."
        )
    if clean:
        try:
            if link.is_symlink() and owned_target(link=link, target=target):
                link.unlink()
        except FileNotFoundError:
            pass
        return
    if not enabled:
        if link.is_symlink():
            print(f"Disabled package still linked: {link}", file=sys.stderr)
        return
    if not target.exists():
        print(f"Linking a package before installation: {target}", file=sys.stderr)
    # A concurrent start can win after the first check. In that case verify
    # the winner's destination exactly as for an existing link.
    if not link.is_symlink():
        try:
            os.symlink(src=target, dst=link)
            return
        except FileExistsError:
            pass
    if not link.is_symlink() or os.readlink(link) != str(target):
        raise ValueError(
            f"Occupied link path: {link}. Expected a link to {target}. "
            "If the checkout is idle, run source stop_cocoa.sh and start again. "
            "Check foreign links and files manually."
        )


def write_missing_ignore_files():
    """Add the names of new projects to the .gitignore files that Cocoa manages.

    git ignores the paths listed in a .gitignore file. Cocoa keeps one in
    projects/ and in each of the four link folders to help prevent accidental
    staging of a project or a link. Each file is created when missing and later only
    extended at its end, so lines a user added stay. A file without the line
    ".gitignore" is treated as the user's own and left alone, and so is a link
    or a non-regular file at that path. A failed write prints a warning and
    never blocks start.

    Side effects:
      creates or appends to up to five .gitignore files; prints warnings to
      standard error.
    """
    names = sorted(project_names())
    for parent in (PROJECTS, DATA, CODE, LIKE, THEORY):
        if not parent.is_dir() or parent.resolve() != parent:
            continue
        path = parent / ".gitignore"
        try:
            if path.is_symlink() or (path.exists() and not path.is_file()):
                continue
            text = path.read_text() if path.is_file() else ""
            existing = set(text.splitlines())
            if text and ".gitignore" not in existing:
                continue
            missing = [n for n in names + [".gitignore"] if n not in existing]
            if not missing:
                continue
            prefix = "\n" if text and not text.endswith("\n") else ""
            # O_APPEND leaves earlier rules intact even if a second start
            # appends first. O_NOFOLLOW protects a user's symlink at this path.
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW
            fd = os.open(
                path=path,
                flags=flags,
                mode=0o644,
            )
            with os.fdopen(fd, "a") as out:
                out.write(prefix + "\n".join(missing) + "\n")
        except (OSError, UnicodeError) as exc:
            print(f"Warning: could not update {path}: {exc}", file=sys.stderr)


def main():
    """Read the action and the scope, then create or remove the links.

    action is "start" or "stop"; scope is "external" (package links),
    "projects" (project links) or "all". The helper refuses to run for a
    checkout other than ROOTDIR, so a terminal active in one checkout never
    changes the links of another. At stop it lists every checked link that is
    still there, so the user can inspect a link Cocoa did not recognize before
    starting again.

    Raises:
      ValueError when ROOTDIR names another checkout; KeyError when ROOTDIR is
      unset.

    Side effects:
      creates or removes links, adds missing ignore rules and reports conflicts.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "stop"))
    parser.add_argument("scope", choices=("external", "projects", "all"))
    args = parser.parse_args()
    if Path(os.environ["ROOTDIR"]).resolve() != ROOT:
        raise ValueError(
            f"CoCoA checkout mismatch. ROOTDIR is {os.environ['ROOTDIR']}, "
            f"expected {ROOT}. Activate the matching checkout first."
        )
    clean = "stop" == args.action
    checked = set()
    if "projects" != args.scope:
        for item in external_links():
            apply_link(
                link=item[0],
                target=item[1],
                enabled=item[2],
                clean=clean,
            )
            checked.add(item[0])
    if "external" != args.scope:
        for item in project_links(clean=clean):
            apply_link(
                link=item[0],
                target=item[1],
                enabled=item[2],
                clean=clean,
            )
            checked.add(item[0])
        if not clean:
            write_missing_ignore_files()
    if clean:
        kept = [link for link in sorted(checked) if link.is_symlink()]
        if kept:
            print(
                f"Kept {len(kept)} links that CoCoA does not manage. "
                "Your own links can stay.",
                file=sys.stderr,
            )
            for link in kept:
                print(f"  {link} -> {os.readlink(link)}", file=sys.stderr)


if "__main__" == __name__:
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"CoCoA links: {exc}")
