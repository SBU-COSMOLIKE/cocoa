"""Create and remove the symbolic links that expose Cocoa's packages to Cobaya.

Cobaya finds a likelihood or theory given by name inside cobaya/cobaya/likelihoods
and cobaya/cobaya/theories. Cocoa therefore links each enabled likelihood and
theory package there even before installation, and the Cosmolike Core folders cfastpt, cosmolike and
log.c into external_modules/code. It also links the interface, data, likelihood
and theory folders of every project into external_modules/code,
external_modules/data and the two Cobaya folders.

Several terminals and jobs can use one checkout at the same time, so every link
follows two rules:

- Start creates only a missing link and leaves a correct one in place, so a
  running program never sees a link disappear.
- Stop removes a link only when its name and target match a managed layout.
  It leaves other links and real files alone.

A path that holds something else stops start with an error that names it. The
helper refuses to run when ROOTDIR names another checkout. The data directory
can be on another disk.

start_cocoa.sh, stop_cocoa.sh and the project helpers call it as
    python -IBS managed_links.py start|stop external|projects|all
"""

import argparse
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "external_modules/code"
DATA = ROOT / "external_modules/data"
LIKE = ROOT / "cobaya/cobaya/likelihoods"
THEORY = ROOT / "cobaya/cobaya/theories"
PROJECTS = ROOT / "projects"


def component(key, default):
    """Return the folder name that a NAME key sets, or its default.

    The name must be one plain folder name (no slash, "." or ".."), so a key can
    never move a link target out of its parent folder.
    """
    name = os.environ.get(key) or default
    if name in (".", "..") or Path(name).name != name:
        raise ValueError(f"Invalid {key}: {name}")
    return name


def external_links():
    """Yield (link, target, enabled) for every package link outside the projects.

    enabled is False when the package's IGNORE key is set. axionHMcode is linked
    only when INSTALL_AXIE_CAMB_V2 is set.
    """
    core = CODE / component("COSMOLIKE_NAME", "cosmolike_core")
    enabled = not os.environ.get("IGNORE_COSMOLIKE_CODE")
    for name in ("cfastpt", "cosmolike", "log.c"):
        yield CODE / name, core / name, enabled
    for key, name in (("ACTDR6_CMBONLY_NAME", "act_dr6_cmbonly"),
                      ("ACTDR6_MFLIKE_NAME", "act_dr6_mflike")):
        yield LIKE / name, CODE / component(key, name) / name, not os.environ.get("IGNORE_ACTDR6_CODE")
    for key, name in (("PL2020_HILLIPOP_NAME", "planck_2020_hillipop"),
                      ("PL2020_LOLLIPOP_NAME", "planck_2020_lollipop")):
        yield LIKE / name, CODE / component(key, name) / name, not os.environ.get("IGNORE_LIPOP_LIKELIHOOD_CODE")
    so = CODE / component("SO_MFLIKE_NAME", "mflike") / "mflike"
    for parent in (LIKE, THEORY):
        yield parent / "mflike", so, not os.environ.get("IGNORE_SIMONS_OBSERVATORY_LIKELIHOOD_CODE")
    emulators = CODE / "emulators"
    soliket = emulators / component("COSMOPOWER_SOLIKET_NAME", "soliket")
    yield THEORY / "cosmopower", soliket / "soliket/cosmopower", not os.environ.get("IGNORE_COSMOPOWER_CODE")
    emultrf = emulators / component("EMULTRF_NAME", "emultrf")
    for name in ("emulcmb", "emulbaosn", "emultheta", "emulrdrag", "emul_cosmic_shear",
                 "emul_ggl", "emul_wtheta", "emulmps"):
        yield THEORY / name, emultrf / name, not os.environ.get("IGNORE_EMULTRF_CODE")
    for key, name, target, ignore in (
        ("FASTPT_WRAPPER_NAME", "fastpt", "PyFAST-PT", "IGNORE_FASTPT_CODE"),
        ("BFMT_NAME", "bfmt", "baryon_suppression", "IGNORE_BFMT_CODE"),
    ):
        yield THEORY / name, CODE / component(key, target), not os.environ.get(ignore)
    axion = component("AXION_HMCODE_NAME", "axionHMcode")
    yield THEORY / axion, CODE / axion, bool(os.environ.get("INSTALL_AXIE_CAMB_V2"))
    yield THEORY / "bihalofit", core / "theory/bihalofit", enabled and not os.environ.get("IGNORE_BIHALOFIT_CODE")


def project_links(clean):
    """Yield (link, target, True) for the four linked folders of every project.

    At start, only folders that exist are linked. At stop, links whose project
    folder was deleted are included too, so stop can still remove them.
    """
    projects = {p.name for p in PROJECTS.iterdir()
                if not p.name.startswith(".") and p.name != "example" and p.is_dir() and not p.is_symlink()}
    for parent, part in ((CODE, "interface"), (DATA, "data"), (LIKE, "likelihood"), (THEORY, "theory")):
        names = projects
        if clean and parent.is_dir():
            names = projects | {p.name for p in parent.iterdir() if p.is_symlink() and p.name != "example"}
        for name in sorted(names):
            source = PROJECTS / name / part
            if clean or source.is_dir():
                yield parent / name, source, True


def owned_target(link, target):
    """Allow a previous package name within the same checkout.

    A NAME key selects one folder under external_modules/code, or one
    under its emulators directory. The rest of the target must match.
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
    if len(before) == 1:
        return link in (THEORY / "bfmt", THEORY / "fastpt")
    index = 1 if after[0] == "emulators" else 0
    return (len(before) > index + 1 and before[:index] == after[:index]
            and before[index + 1:] == after[index + 1:])


def apply_link(link, target, enabled, clean):
    """Create a missing link at start, or remove a managed link at stop.

    Start leaves a correct link alone, also one that another start created a
    moment earlier, and fails on a path that holds anything else. For a disabled
    package it only reports a link that is still there. Stop removes the link
    only when its target matches a managed layout.
    """
    if link.parent not in (DATA, CODE) and link.parent.resolve() != link.parent:
        raise ValueError(f"Refusing to change links through a redirected directory: {link.parent}")
    if clean:
        try:
            if link.is_symlink() and owned_target(link, target):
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
    if not link.is_symlink():
        try:
            os.symlink(target, link)
            return
        except FileExistsError:
            pass
    if not link.is_symlink() or os.readlink(link) != str(target):
        raise ValueError(f"Occupied link path: {link}. Expected a link to {target}. "
                         "If the checkout is idle, run source stop_cocoa.sh and start again. "
                         "Check foreign links and files manually.")


def write_missing_ignore_files():
    """Register newly added projects without truncating an existing ignore file."""
    names = sorted(p.name for p in PROJECTS.iterdir()
                   if not p.name.startswith(".") and p.name != "example" and p.is_dir() and not p.is_symlink())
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
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o644)
            with os.fdopen(fd, "a") as out:
                out.write(prefix + "\n".join(missing) + "\n")
        except (OSError, UnicodeError) as exc:
            print(f"Warning: could not update {path}: {exc}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "stop"))
    parser.add_argument("scope", choices=("external", "projects", "all"))
    args = parser.parse_args()
    if Path(os.environ["ROOTDIR"]).resolve() != ROOT:
        raise ValueError("CoCoA checkout mismatch")
    clean = args.action == "stop"
    checked = set()
    if args.scope != "projects":
        for item in external_links():
            apply_link(*item, clean)
            checked.add(item[0])
    if args.scope != "external":
        for item in project_links(clean):
            apply_link(*item, clean)
            checked.add(item[0])
        if not clean:
            write_missing_ignore_files()
    if clean:
        kept = [link for link in sorted(checked) if link.is_symlink()]
        if kept:
            print(f"Kept {len(kept)} unrecognized links. Check their targets before restarting.", file=sys.stderr)
            for link in kept:
                print(f"  {link} -> {os.readlink(link)}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"CoCoA links: {exc}")
