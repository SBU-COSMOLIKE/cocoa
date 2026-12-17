"""Compare the repeated pieces of the installation scripts with each other.

The installation scripts repeat their helpers on purpose: every script
carries its own copy of cdfolder, error, gitclone and the rest, so each
script reads and runs on its own. The cost is drift: a fix applied to some
copies and missed in others. These checks find drift without running any
script.

How the comparison works: bash itself parses each function and prints it
back in one standard layout with `declare -f <name>` (comments dropped,
spacing and indentation fixed). Two copies that print the same text are
the same code, however they were formatted. A copy that prints different
text is a different "form" of the helper.

Some helpers have more than one form on purpose (the project-loop scripts
report errors through a different message function, for example). Those
are listed in KNOWN_FORMS with the number of forms and the reason. When a
fix reaches some copies but not all, the number of forms grows and the
check fails, printing which files hold which form.

Run from the Cocoa folder (no installation and no network are needed):

    python -m pytest -p no:cacheprovider installation_scripts/test
"""
from pathlib import Path
import re
import subprocess

import pytest


# This file sits in Cocoa/installation_scripts/test/.
SCRIPTS = Path(__file__).resolve().parents[1]

# Functions whose body is a per-script list by design (the variables and
# functions that script defines), so their copies are not compared.
PER_SCRIPT = ("unset_env_vars", "unset_env_funcs")

# Helpers with more than one form on purpose: name -> (forms, reason).
# Every helper not listed here must have exactly one form.
KNOWN_FORMS = {
    "error": (
        3,
        "delete_link_all_projects.sh and stop_all_projects.sh report through "
        "fail_script_msg2; flags_check.sh runs before the cleanup functions "
        "exist and unsets only itself",
    ),
    "unset_all": (
        2,
        "delete_link_all_projects.sh and stop_all_projects.sh return to "
        "ROOTDIR with their own message instead of cdroot",
    ),
    "cdfolder": (
        2,
        "the failure message is written 'CD FOLDER: <dir>' in most scripts "
        "and 'CD FOLDER <dir>' in most compile scripts; both are harmless",
    ),
    "gitclone": (
        2,
        "setup_cosmolike_projects.sh names its temporary clone folder "
        ".<name>.clone.XXXXXX (hidden), the others <name>.clone.XXXXXX",
    ),
    "cpfile": (
        2,
        "start_all_projects.sh copies folders (cp -r)",
    ),
    "warning": (
        2,
        "stop_all_projects.sh reports through warning_script_msg2",
    ),
    "gitact1": (
        3,
        "three different functions that share a name: core packages, "
        "Cosmolike projects and private projects",
    ),
    "gitact2": (
        2,
        "two different functions that share a name: core packages and the "
        "project scripts",
    ),
}

# A function definition at the start of a line: name () { or function name {
DEFINITION = re.compile(
    r"^(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(\))?\s*\{\s*$"
)


def function_texts(
    path,  # bash file to read
):
    """Cut every top-level function definition out of a bash file.

    A definition starts with `name () {` (or `function name {`) at the
    start of a line and ends at the first line that is exactly `}`, which
    is how every installation script closes its functions.

    Arguments:
      path = Path of the bash file.
    Returns:
      a list of (function name, definition text) pairs.
    """
    found = []
    lines = path.read_text().split("\n")
    index = 0
    while index < len(lines):
        match = DEFINITION.match(lines[index])
        if not match:
            index += 1
            continue
        end = index + 1
        while end < len(lines) and "}" != lines[end]:
            end += 1
        text = "\n".join(lines[index:end + 1])
        found.append((match.group(1), text))
        index = end + 1
    return found


def standard_form(
    name,  # function name
    text,  # its definition
):
    """Let bash parse a function and print it back in its standard layout.

    Arguments:
      name = the function name.
      text = the definition text.
    Returns:
      the text `declare -f name` prints, or a marker naming the parse error.
    """
    result = subprocess.run(
        ["bash", "-c", text + "\ndeclare -f " + name],
        capture_output=True,
        text=True,
    )
    if 0 != result.returncode:
        return "BASH COULD NOT PARSE: " + result.stderr.strip()
    return result.stdout


def helper_copies():
    """Collect the standard form of every helper copied into three or more files.

    Returns:
      a dictionary: helper name -> {file name: standard form}.
    """
    copies = {}
    for path in sorted(SCRIPTS.glob("*.sh")):
        for name, text in function_texts(path=path):
            if name in PER_SCRIPT:
                continue
            copies.setdefault(name, {})[path.name] = standard_form(
                name=name,
                text=text,
            )
    shared = {}
    for name, per_file in copies.items():
        if 3 <= len(per_file):
            shared[name] = per_file
    return shared


def describe_forms(
    per_file,  # {file name: standard form}
):
    """Group files by form, largest group first, for a failure message.

    Arguments:
      per_file = the copies of one helper.
    Returns:
      a text block: one line per form with its files, then each smaller
      form shown as the lines that differ from the largest one.
    """
    groups = {}
    for file_name, form in per_file.items():
        groups.setdefault(form, []).append(file_name)
    ordered = sorted(groups.items(), key=group_size, reverse=True)
    reference = ordered[0][0].split("\n")
    lines = []
    for number, (form, files) in enumerate(ordered, start=1):
        lines.append(f"form {number} ({len(files)} files): {sorted(files)[:8]}")
        if 1 < number:
            for line in form.split("\n"):
                if line not in reference:
                    lines.append("    differs: " + line.strip())
    return "\n".join(lines)


def group_size(
    item,  # (form, files) pair
):
    """Return the number of files sharing one form (the sort key)."""
    return len(item[1])


SHARED = helper_copies()


@pytest.mark.parametrize("name", sorted(SHARED))
def test_helper_copies_agree(name):
    """Check that every copy of a helper has the expected number of forms.

    Arguments:
      name = the helper (a function defined in three or more files).
    Raises:
      AssertionError listing the forms and the lines where they differ;
      apply the same change to every copy, or, for a deliberate new form,
      add it to KNOWN_FORMS with its reason.
    """
    per_file = SHARED[name]
    forms = set(per_file.values())
    allowed = KNOWN_FORMS.get(name, (1, ""))[0]
    assert allowed == len(forms), (
        f"{name} has {len(forms)} forms across {len(per_file)} files, "
        f"expected {allowed}:\n" + describe_forms(per_file=per_file)
    )


# Folder variables that two setup scripts use instead of PACKDIR in their
# revision block; replacing them makes the blocks comparable.
OTHER_FOLDERS = (
    ("${COB:?}", "${PACKDIR:?}"),
    ("${COB}", "${PACKDIR}"),
    ("${ECODEF:?}/${TFOLDER:?}", "${PACKDIR:?}"),
    ("${ECODEF}/${TFOLDER}", "${PACKDIR}"),
)


def test_revision_blocks_agree():
    """Check that every "Resolve the requested revision" block is the same code.

    Each setup script that clones a repository repeats the block that turns
    <NAME>_GIT_COMMIT, _GIT_BRANCH or _GIT_TAG into a checkout. The blocks
    differ only by the package name (CAMB_GIT_COMMIT, "CAMB GIT FETCH") and
    by the folder variable; with both made generic, every block must have
    the same standard form.

    Raises:
      AssertionError listing the forms and where they differ.
    """
    per_block = {}
    pattern = r"# Resolve the requested revision[\s\S]*?\n  fi\nfi\n"
    for path in sorted(SCRIPTS.glob("setup_*.sh")):
        text = path.read_text()
        for number, match in enumerate(re.finditer(pattern, text), start=1):
            block = match.group(0)
            prefix = re.search(r"\$\{(\w+)_GIT_COMMIT", block).group(1)
            # the package name, in keys (CAMB_GIT_TAG) and messages (CAMB GIT)
            generic = re.sub(r"\b" + prefix + r"(?=_|\b)", "PKG", block)
            for specific, common in OTHER_FOLDERS:
                generic = generic.replace(specific, common)
            wrapped = "block () {\n" + generic + "\n}"
            form = standard_form(name="block", text=wrapped)
            per_block[f"{path.name} #{number}"] = form
    assert 30 <= len(per_block), f"expected 30+ blocks, found {len(per_block)}"
    forms = set(per_block.values())
    assert 1 == len(forms), (
        f"The revision blocks have {len(forms)} forms; apply the same change "
        "to every copy:\n" + describe_forms(per_file=per_block)
    )


def name_fallbacks(
    path,  # bash file to read
):
    """Read the fallback folder names a script gives its <NAME>_NAME keys.

    `${CAMB_NAME:-"CAMB"}` means: the value of CAMB_NAME, or CAMB when the
    key is unset. The fallback decides the folder when the user removes the
    key from set_installation_options.sh.

    Arguments:
      path = Path of the bash file.
    Returns:
      a dictionary: key -> set of fallback values found in the file.
    """
    fallbacks = {}
    text = path.read_text()
    for match in re.finditer(r"""\$\{([A-Z0-9_]+_NAME):-["']?([^"'}]+)["']?\}""", text):
        fallbacks.setdefault(match.group(1), set()).add(match.group(2))
    return fallbacks


def test_setup_and_compile_use_the_same_folder():
    """Check that setup_X.sh and compile_X.sh fall back to the same folder.

    The setup script clones into the folder its <NAME>_NAME key names and
    the compile script builds there. If their fallbacks differ, removing the
    key makes compile look for a folder setup never created.

    Raises:
      AssertionError listing each key whose fallbacks disagree.
    """
    problems = []
    for setup in sorted(SCRIPTS.glob("setup_*.sh")):
        compile_script = SCRIPTS / setup.name.replace("setup_", "compile_", 1)
        if not compile_script.exists():
            continue
        cloned = name_fallbacks(path=setup)
        built = name_fallbacks(path=compile_script)
        for key in sorted(set(cloned) & set(built)):
            if cloned[key] != built[key]:
                problems.append(
                    f"{key}: {setup.name} {sorted(cloned[key])}, "
                    f"{compile_script.name} {sorted(built[key])}"
                )
    assert [] == problems, (
        "These setup/compile pairs fall back to different folders:\n  "
        + "\n  ".join(problems)
    )


def unset_functions(
    text,  # bash source
):
    """Read every function name passed to `unset -f` in a bash text.

    Arguments:
      text = the file contents, with backslash continuations joined.
    Returns:
      a set of names.
    """
    names = set()
    for listed in re.findall(r"unset -f ([^\n;|&]+)", text):
        for name in listed.split():
            names.add(name)
    return names


def package_scripts():
    """List the setup_, compile_ and unxv_ scripts in name order."""
    found = []
    for prefix in ("setup_", "compile_", "unxv_"):
        found.extend(SCRIPTS.glob(prefix + "*.sh"))
    return sorted(found)


def test_package_scripts_unset_their_functions():
    """Check that every function a package script defines is removed again.

    A function survives in the user's shell unless the script unsets it
    (in its unset_env_funcs or unset_all) or stop_cocoa.sh does (the
    `unset -f` block of flags_impl_unset_keys.sh). One script's list is per
    script by design, so this is the comparison that applies to it: what
    the script defines against what it removes.

    Raises:
      AssertionError listing each function nothing removes.
    """
    at_stop = unset_functions(
        text=(SCRIPTS / "flags_impl_unset_keys.sh").read_text(),
    )
    problems = []
    for path in package_scripts():
        defined = set()
        for name, text in function_texts(path=path):
            defined.add(name)
        joined = path.read_text().replace("\\\n", " ")
        removed = unset_functions(text=joined) | at_stop
        for name in sorted(defined - removed):
            problems.append(f"{path.name}: {name}")
    assert [] == problems, (
        "Nothing removes these functions from the user's shell; add them to "
        "the script's unset_env_funcs:\n  " + "\n  ".join(problems)
    )
