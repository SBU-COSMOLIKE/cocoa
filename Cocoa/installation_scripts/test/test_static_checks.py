"""Read every installation script and check the rules all of them follow.

Cocoa installs each package with two bash scripts: setup_<name>.sh downloads
it and compile_<name>.sh builds it (unxv_<name>.sh unpacks large data). The
scripts repeat the same structure on purpose, so each one reads on its own.
These checks never run a script: they read the text and look for the
mistakes that cost the most when one slips through.

Terms used below:
- A script is "sourced" (source setup_camb.sh), never executed, so it runs
  inside the user's own shell. An `exit` there closes that shell.
- A package script ends with `return 55`. setup_cocoa.sh and compile_cocoa.sh
  remember a script as finished only when it returns 55.
- An IGNORE key (IGNORE_CAMB_CODE=1) skips a package: the script's first
  command tests the key and returns 99.
- flags_impl_unset_keys.sh unsets every variable and function that Cocoa
  invents, so stop_cocoa.sh leaves the shell as it found it. Variables that
  existed before Cocoa (OMP_NUM_THREADS, PATH, ...) are instead saved by
  flags_save_old.sh and restored by flags_recover_old.sh.
- A "pin" fixes the revision of a downloaded repository: exactly one of
  <NAME>_GIT_COMMIT, <NAME>_GIT_BRANCH or <NAME>_GIT_TAG is active.

Run from the Cocoa folder (no installation and no network are needed):

    python -m pytest -p no:cacheprovider installation_scripts/test
"""
from pathlib import Path
import re
import shlex
import subprocess

import pytest


# The Cocoa folder: this file sits in Cocoa/installation_scripts/test/.
COCOA = Path(__file__).resolve().parents[2]
SCRIPTS = COCOA / "installation_scripts"

# The scripts a user sources by hand from the Cocoa folder. They are not
# package scripts, so they have no IGNORE key and do not return 55.
RUNNERS = (
    "setup_cocoa.sh",
    "compile_cocoa.sh",
    "start_cocoa.sh",
    "stop_cocoa.sh",
    "set_installation_options.sh",
)

# Package scripts that loop over several projects, each with its own key,
# so their first command is not a single skip guard.
PROJECT_LOOPS = (
    "setup_cosmolike_projects.sh",
    "setup_private_projects.sh",
    "compile_all_projects.sh",
)

# compile_cocoa.sh runs compile_all_projects.sh inside a subshell on every
# run and never caches it, so that script needs no `return 55`.
NEVER_CACHED = ("compile_all_projects.sh",)


def package_scripts():
    """List the setup_, compile_ and unxv_ scripts in name order.

    Returns:
      a sorted list of Path objects in installation_scripts/.
    """
    found = []
    for prefix in ("setup_", "compile_", "unxv_"):
        found.extend(SCRIPTS.glob(prefix + "*.sh"))
    return sorted(found)


def all_shell_files():
    """List every bash file a user sources: package scripts, helpers, runners.

    Returns:
      a sorted list of Path objects.
    """
    found = sorted(SCRIPTS.glob("*.sh"))
    for name in RUNNERS:
        found.append(COCOA / name)
    return found


def logical_lines(
    path,  # bash file to read
):
    """Join backslash-continued lines, so one command is one string.

    A long command in these scripts is split with a trailing backslash; a
    rule about a command (an rm path, a pip flag) must see all its parts.

    Arguments:
      path = Path of the bash file.
    Returns:
      a list of (first line number, joined text) pairs, comments included.
    """
    joined = []
    pending = ""
    start = 0
    lines = path.read_text().split("\n")
    for number, line in enumerate(lines, start=1):
        if "" == pending:
            start = number
        stripped = line.rstrip()
        if stripped.endswith("\\"):
            # drop the backslash and keep reading the same command
            pending = pending + stripped[:-1] + " "
            continue
        joined.append((start, pending + line))
        pending = ""
    return joined


def code_lines(
    path,  # bash file to read
):
    """Return the logical lines that are neither blank nor comments.

    Arguments:
      path = Path of the bash file.
    Returns:
      a list of (line number, text) pairs.
    """
    kept = []
    for number, text in logical_lines(path=path):
        stripped = text.strip()
        if "" == stripped or stripped.startswith("#"):
            continue
        kept.append((number, text))
    return kept


def short(
    path,  # file to name in a message
):
    """Name a file relative to the Cocoa folder for failure messages."""
    return str(path.relative_to(COCOA))


@pytest.mark.parametrize("path", all_shell_files(), ids=short)
def test_every_script_parses(path):
    """Ask bash to parse each script without running it (bash -n).

    A syntax error in a sourced script stops the installation halfway and
    can leave half of its variables in the user's shell.

    Arguments:
      path = the bash file.
    Raises:
      AssertionError with bash's own message when the file does not parse.
    """
    result = subprocess.run(
        ["bash", "-n", str(path)],
        capture_output=True,
        text=True,
    )
    assert 0 == result.returncode, (
        f"{short(path)} does not parse: {result.stderr.strip()}. "
        "Fix the syntax before sourcing it."
    )


def test_installation_scripts_never_exit():
    """Check that no script in installation_scripts/ calls exit.

    Every script there is sourced into the user's shell, where `exit` closes
    the terminal. A failing step uses `return 1` instead.

    Raises:
      AssertionError listing each file and line that calls exit.
    """
    problems = []
    for path in sorted(SCRIPTS.glob("*.sh")):
        for number, text in code_lines(path=path):
            if re.match(r"\s*exit\b", text):
                problems.append(f"{short(path)}:{number}: {text.strip()}")
    assert [] == problems, (
        "These lines would close the user's shell; use return instead:\n  "
        + "\n  ".join(problems)
    )


# The test "this file was executed, not sourced", in both spellings the
# runners use: BASH_SOURCE[0] equals $0 only for an executed file.
EXECUTED_GUARD = re.compile(
    r'^if \[\[ (?:"\$\{BASH_SOURCE\[0\]\}" == "\$0"'
    r'|! "\$\{BASH_SOURCE\[0\]\}" != "\$0") \]\]; then$'
)


def test_runner_exits_only_when_executed():
    """Allow exit in a runner only inside its "must be sourced" guard.

    Each runner starts with `if [[ "${BASH_SOURCE[0]}" == "$0" ]]` (or its
    double-negative spelling `[[ ! ... != ... ]]`), true only when the file
    is executed as a program; there `exit` ends that separate process and is
    the right call. Anywhere else the runner is sourced.

    Raises:
      AssertionError listing each exit outside the guard.
    """
    problems = []
    for name in RUNNERS:
        path = COCOA / name
        inside_guard = False
        for number, text in code_lines(path=path):
            stripped = text.strip()
            if EXECUTED_GUARD.match(stripped):
                inside_guard = True
            elif inside_guard and "fi" == stripped:
                inside_guard = False
            elif re.match(r"exit\b", stripped) and not inside_guard:
                problems.append(f"{name}:{number}: {stripped}")
    assert [] == problems, (
        "These runner lines run inside the user's shell; use return:\n  "
        + "\n  ".join(problems)
    )


@pytest.mark.parametrize("path", package_scripts(), ids=short)
def test_package_script_ends_with_return_55(path):
    """Check that the last command of a package script is `return 55`.

    The runners cache a step only when it returns 55, so a script that ends
    otherwise is repeated on every installation, or looks failed.

    Arguments:
      path = the package script.
    Raises:
      AssertionError naming the last command found.
    """
    if path.name in NEVER_CACHED:
        pytest.skip(f"{path.name} is never cached (it runs in a subshell)")
    last_number, last_text = code_lines(path=path)[-1]
    assert last_text.strip().startswith("return 55"), (
        f"{short(path)}:{last_number} ends with '{last_text.strip()}'. "
        "End the script with: return 55"
    )


# The first command of a package script: an if on one key, in any of the
# spellings the scripts use ([ ] or [[ ]], with or without :-).
GUARD = re.compile(
    r'^if \[\[? -[nz] "\$\{[A-Z0-9_]+(:-)?\}" \]?\]; then$'
)


@pytest.mark.parametrize("path", package_scripts(), ids=short)
def test_skip_guard_comes_first(path):
    """Check that a package script tests its skip key before anything else.

    The guard must come first: a script that defines a variable or changes
    folder before returning 99 leaves that change in the user's shell even
    when the package is skipped.

    Arguments:
      path = the package script.
    Raises:
      AssertionError showing the first three commands.
    """
    if path.name in PROJECT_LOOPS:
        pytest.skip(f"{path.name} loops over projects, one key each")
    first = code_lines(path=path)[:3]
    texts = []
    for number, text in first:
        texts.append(text.strip())
    assert 3 == len(texts) and GUARD.match(texts[0]), (
        f"{short(path)} starts with {texts}. The first command must be: "
        'if [ -n "${IGNORE_<NAME>_CODE:-}" ]; then return 99; fi'
    )
    assert "return 99" == texts[1] and "fi" == texts[2], (
        f"{short(path)}: the skip guard must contain only 'return 99'; "
        f"found {texts[1:]}"
    )


def test_rm_paths_are_guarded():
    """Check that every rm -r/-f names its path through ${VAR:?}.

    `rm -rf "${PACKDIR}/"` with PACKDIR unset becomes `rm -rf "/"`. The :?
    form stops the script instead when the variable is unset or empty.

    Raises:
      AssertionError listing each unguarded rm.
    """
    problems = []
    for path in all_shell_files():
        for number, text in code_lines(path=path):
            removes = re.search(r"(^|[\s;&|(])rm\s+-[A-Za-z]*[rf]", text)
            if removes and ":?" not in text:
                problems.append(f"{short(path)}:{number}: {text.strip()}")
    assert [] == problems, (
        "Give each of these rm paths the ${VAR:?} guard:\n  "
        + "\n  ".join(problems)
    )


def test_compile_scripts_stay_offline():
    """Check that compile scripts download nothing.

    Compile scripts may run on compute nodes without network access, so
    they never clone, fetch or download, and pip installs only the local
    copy the setup script fetched (--no-index).

    Raises:
      AssertionError listing each line that would use the network.
    """
    problems = []
    for path in sorted(SCRIPTS.glob("compile_*.sh")):
        for number, text in code_lines(path=path):
            if re.search(r"\bgit\s+(clone|fetch|pull)\b|\b(wget|curl)\s", text):
                problems.append(f"{short(path)}:{number}: download")
            uses_pip = "PIP3" in text and re.search(r"\binstall\b", text)
            if uses_pip and "--no-index" not in text:
                problems.append(f"{short(path)}:{number}: pip without --no-index")
    assert [] == problems, (
        "Compile scripts must work offline; move these steps to setup:\n  "
        + "\n  ".join(problems)
    )


def unset_names(
    kind,  # "v" for variables, "f" for functions
):
    """Read the names that flags_impl_unset_keys.sh unsets, in file order.

    Arguments:
      kind = "v" (unset -v lines) or "f" (unset -f lines).
    Returns:
      a list of names.
    """
    text = (SCRIPTS / "flags_impl_unset_keys.sh").read_text()
    return re.findall(r"^unset -" + kind + r" (\S+)", text, flags=re.MULTILINE)


@pytest.mark.parametrize("kind", ["v", "f"])
def test_unset_lists_are_sorted(kind):
    """Check that the unset lists are in case-insensitive alphabetical order.

    The order lets a reader spot a missing key at a glance. It compares the
    names upper-cased, character by character (as LC_ALL=C sort -f does), so
    '_' sorts after the letters.

    Arguments:
      kind = "v" (variables) or "f" (functions).
    Raises:
      AssertionError naming the first pair out of order.
    """
    names = unset_names(kind=kind)
    for before, after in zip(names, names[1:]):
        assert before.upper() <= after.upper(), (
            f"flags_impl_unset_keys.sh: 'unset -{kind} {after}' must come "
            f"before 'unset -{kind} {before}'. Move it to its sorted place."
        )


def assigned_names(
    path,  # bash file that sets keys
):
    """Read the names a file assigns at the start of a line (export or not).

    Arguments:
      path = Path of set_installation_options.sh or flags_derived.sh.
    Returns:
      a set of names.
    """
    names = set()
    for line in path.read_text().split("\n"):
        match = re.match(r"^(export )?([A-Za-z][A-Za-z0-9_]+)=", line)
        if match:
            names.add(match.group(2))
    return names


def saved_and_recovered():
    """Read the variables flags_save_old.sh saves and flags_recover_old.sh restores.

    Returns:
      (saved names, recovered names), two sets without the OLD_ prefix.
    """
    save = (SCRIPTS / "flags_save_old.sh").read_text()
    recover = (SCRIPTS / "flags_recover_old.sh").read_text()
    saved = set(re.findall(r"export OLD_([A-Za-z0-9_]+)=", save))
    recovered = set(re.findall(r"unset OLD_([A-Za-z0-9_]+)", recover))
    return saved, recovered


def test_save_and_recover_lists_match():
    """Check that every saved system variable is also restored, and back.

    flags_save_old.sh copies a variable that existed before Cocoa (PATH,
    OMP_NUM_THREADS, ...) into OLD_<NAME>; flags_recover_old.sh puts it back
    at stop. A name in only one file is either never restored or restored
    from nothing.

    Raises:
      AssertionError listing the names found in one file only.
    """
    saved, recovered = saved_and_recovered()
    only_saved = sorted(saved - recovered)
    only_recovered = sorted(recovered - saved)
    assert [] == only_saved and [] == only_recovered, (
        f"saved but never restored: {only_saved}; restored but never "
        f"saved: {only_recovered}. Add the missing block to the other file."
    )


def test_every_key_is_unset_or_restored():
    """Check that each key Cocoa sets is cleaned when stop_cocoa.sh runs.

    A key set in set_installation_options.sh or flags_derived.sh is either
    unset by flags_impl_unset_keys.sh (a name Cocoa invents) or saved and
    restored (a system variable Cocoa changes). A key in neither stays in
    the user's shell after stop_cocoa.sh.

    Raises:
      AssertionError listing the keys nothing cleans.
    """
    names = assigned_names(path=COCOA / "set_installation_options.sh")
    names = names | assigned_names(path=SCRIPTS / "flags_derived.sh")
    unset = set(unset_names(kind="v"))
    saved, recovered = saved_and_recovered()
    leaks = []
    for name in sorted(names - unset):
        if name not in saved or name not in recovered:
            leaks.append(name)
    assert [] == leaks, (
        f"Nothing cleans these keys at stop_cocoa.sh: {leaks}. Add "
        "'unset -v <KEY>' to flags_impl_unset_keys.sh in sorted order, or a "
        "save/recover pair if the variable existed before Cocoa."
    )


def test_one_revision_per_pin():
    """Check that no repository has two active revision keys.

    The setup scripts prefer COMMIT over BRANCH over TAG, so a second active
    key is silently ignored or, worse, an active BRANCH unpins a TAG.

    Raises:
      AssertionError naming each repository with two or more active keys.
    """
    active = {}
    path = COCOA / "set_installation_options.sh"
    for line in path.read_text().split("\n"):
        match = re.match(r"^\s*export\s+([A-Z0-9_]+)_GIT_(COMMIT|BRANCH|TAG)=", line)
        if match:
            active.setdefault(match.group(1), []).append(match.group(2))
    problems = []
    for name, kinds in sorted(active.items()):
        if 1 < len(kinds):
            problems.append(f"{name}: {kinds}")
    assert [] == problems, (
        "Keep one active revision key per repository and comment out the "
        "others:\n  " + "\n  ".join(problems)
    )


def is_ignored(
    path,  # path relative to the Cocoa folder
):
    """Ask git whether a path inside a clone folder would be ignored.

    Arguments:
      path = a file path relative to Cocoa/ (the file need not exist).
    Returns:
      True when a .gitignore rule matches, False otherwise. A folder that is
      a symbolic link counts as not ignored here (git refuses to look past
      it); the caller tries the next possible location.
    """
    result = subprocess.run(
        ["git", "check-ignore", "-q", path],
        cwd=COCOA,
        capture_output=True,
        text=True,
    )
    return 0 == result.returncode


def test_clone_folders_are_ignored():
    """Check that every default clone folder is ignored by git.

    A cloned package is a git repository of its own. If its folder is not
    ignored, `git add --all` in Cocoa records it as a broken submodule. The
    folder name is the default value of a <NAME>_NAME key; the clone lands
    in projects/, external_modules/code/ or external_modules/data/.

    Raises:
      AssertionError listing the keys whose folder no rule ignores.
    """
    if not (COCOA.parent / ".git").exists() and not (COCOA / ".git").exists():
        pytest.skip("not a git checkout: .gitignore rules cannot be asked")
    options = (COCOA / "set_installation_options.sh").read_text()
    problems = []
    for line in options.split("\n"):
        match = re.match(r"""^\s*export\s+([A-Z0-9_]+_NAME)=["']?([^"'\s#]+)""", line)
        if not match:
            continue
        key = match.group(1)
        folder = match.group(2)
        found = False
        for parent in ("projects", "external_modules/code", "external_modules/data"):
            # a file inside the folder: rules such as 'CAMB/' match folders only
            if is_ignored(path=f"{parent}/{folder}/inside"):
                found = True
                break
        if not found:
            problems.append(f"{key}={folder}")
    assert [] == problems, (
        "No .gitignore rule covers these clone folders; add each one to "
        "Cocoa/.gitignore next to its neighbors:\n  " + "\n  ".join(problems)
    )


def test_pip_pins_are_exact():
    """Check that every package in the pip lists has an exact == version.

    setup_pip_core_packages.sh installs the PIPCP* lists into .local, which
    shadows the conda environment. A range (>=) lets pip upgrade a package
    on a later install, so two users end up with different versions.

    Raises:
      AssertionError listing each entry without ==.
    """
    text = (SCRIPTS / "setup_pip_core_packages.sh").read_text()
    problems = []
    lists = re.finditer(
        r"^\s*(PIPCP\w*)=\(\n(.*?)^\s*\)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    for match in lists:
        for line in match.group(2).split("\n"):
            stripped = line.strip()
            # comment lines may contain quotes (pip's resolver): skip them
            if "" == stripped or stripped.startswith("#"):
                continue
            # the entry is the first quoted string of the line
            entry = re.match(r"""["']([^"']+)["']""", stripped)
            if entry and "==" not in entry.group(1):
                problems.append(f"{match.group(1)}: {entry.group(1)}")
    assert [] == problems, (
        "Pin these packages to one exact version (name==x.y.z):\n  "
        + "\n  ".join(problems)
    )


def test_ml_lists_omit_documentation_tools():
    """Check that the three ML pip lists omit mkdocs-material and mkdocstrings."""
    script = (SCRIPTS / "setup_pip_core_packages.sh").read_text()
    lists = re.findall(r"^\s*PIPCPML=\((.*?)^\s*\)", script, re.MULTILINE | re.DOTALL)
    assert 3 == len(lists), f"Expected three PIPCPML lists, found {len(lists)}"
    for number, entries in enumerate(lists, start=1):
        names = {
            re.sub(r"[-_.]+", "-", re.split(r"[=\[]", entry, maxsplit=1)[0].lower())
            for entry in shlex.split(entries, comments=True)
        }
        tools = names.intersection({"mkdocs-material", "mkdocstrings"})
        assert not tools, f"Remove {sorted(tools)} from PIPCPML list {number}"


def test_pip_pins_match_the_conda_environment():
    """Check that the core pip list and cocoapy311.yml pin the same versions.

    PIPCP installs into .local, which shadows the conda environment, so a
    package pinned in both places must have one version: otherwise the
    .local copy silently replaces the version the environment was solved
    and tested with. PIPCP is the list that matters, because the ML step
    reinstalls it last. Entries whose version is a shell
    variable (numpy) are left out.

    Raises:
      AssertionError listing each package with two different versions.
    """
    environment = COCOA.parent / "cocoapy311.yml"
    if not environment.exists():
        pytest.skip("cocoapy311.yml is not next to the Cocoa folder")
    conda_pins = {}
    for line in environment.read_text().split("\n"):
        match = re.match(r"^\s*-\s*([A-Za-z0-9_.\[\]-]+)==([0-9][^\s#]*)", line)
        if match:
            # pip treats -, _ and . in names alike, and ignores case
            name = re.sub(r"[-_.]+", "-", match.group(1).lower())
            conda_pins[name] = match.group(2)
    script = (SCRIPTS / "setup_pip_core_packages.sh").read_text()
    core = re.search(r"^PIPCP=\(\n(.*?)^\s*\)", script, flags=re.MULTILINE | re.DOTALL)
    problems = []
    for line in core.group(1).split("\n"):
        stripped = line.strip()
        if "" == stripped or stripped.startswith("#"):
            continue
        entry = re.match(r"""["']([^"']+)["']""", stripped).group(1)
        # numpy's version is a variable with two values (COCOA_FORCE_NUMPY_1_23)
        if "${" in entry:
            continue
        name, version = entry.split("==")
        key = re.sub(r"[-_.]+", "-", name.lower())
        if key in conda_pins and conda_pins[key] != version:
            problems.append(f"{name}: PIPCP {version}, cocoapy311.yml {conda_pins[key]}")
    assert [] == problems, (
        "Give these packages one version in setup_pip_core_packages.sh and "
        "cocoapy311.yml:\n  " + "\n  ".join(problems)
    )


def test_interrupted_clone_folders_are_ignored():
    """Check that git ignores the folder an interrupted clone leaves behind.

    gitclone clones into <name>.clone.XXXXXX (setup_cosmolike_projects.sh:
    .<name>.clone.XXXXXX) and renames it when the clone finishes. A clone
    killed half-way leaves that folder, with a repository inside; without
    a .gitignore rule, `git add --all` would record it as a broken
    submodule.

    Raises:
      AssertionError listing the leftover paths no rule ignores.
    """
    if not (COCOA.parent / ".git").exists() and not (COCOA / ".git").exists():
        pytest.skip("not a git checkout: .gitignore rules cannot be asked")
    problems = []
    for parent in ("projects", "external_modules/code"):
        for name in ("package.clone.Ab12Cd", ".package.clone.Ab12Cd"):
            path = f"{parent}/{name}/repo/file"
            if not is_ignored(path=path):
                problems.append(path)
    assert [] == problems, (
        "Add a .gitignore rule for interrupted clones:\n  " + "\n  ".join(problems)
    )
