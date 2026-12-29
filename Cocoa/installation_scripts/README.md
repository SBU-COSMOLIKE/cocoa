# The installation scripts

# Table of contents

1. [Anatomy of one script: setup_pyspk.sh](#anatomy)
2. [The compile side: compile_pyspk.sh](#compile_side)
3. [How a full installation runs](#full_installation)
4. [Environment hygiene](#hygiene)
5. [Adding a new package](#new_package)
6. [Appendices about the installation scripts](#appendix)
   1. [FAQ: How do I install or redo a single package?](#faq-single-package)
   2. [FAQ: Why do compile scripts never use the internet?](#faq-compile-offline)
   3. [FAQ: Why did my second run skip a package?](#faq-cache-skip)
   4. [FAQ: Why must these scripts never call exit?](#faq-no-exit)
   5. [FAQ: What does `unset_all: command not found` mean?](#faq-unset-all-twice)
   6. [FAQ: What changes when Cocoa is installed on NFS or GPFS?](#faq-nfs-gpfs)
   7. [FAQ: How do Slurm jobs use the bytecode cache on NFS or GPFS?](#faq-nfs-gpfs-jobs)
   8. [FAQ: What does "another core installation is active or its lock remains" mean?](#faq-pip-core-lock)
   9. [FAQ: How are the project libraries built on NFS or GPFS?](#faq-nfs-gpfs-projects)

This folder holds the scripts that download, build, and register every
external package Cocoa uses. Two runners one folder up, `setup_cocoa.sh` and
`compile_cocoa.sh`, source them in a fixed order during a full installation;
each script can also be sourced on its own to redo one package.

The file names follow five families:

- `setup_*.sh` — download one package (git clone, wget). Setup scripts may
  use the internet.
- `compile_*.sh` — build and install what the matching setup script
  downloaded. Compile scripts never use the internet, because they may run
  on compute nodes without network access.
- `unxv_*.sh` — fetch one dataset into `external_modules/data`: most unpack
  an archive with `tar`, some download it first (`wget`, then `tar` or
  `unzip`), and some clone a data repository with git.
  `unxv_core_packages.sh` unpacks the source archives of the core libraries
  into `cocoa_installation_libraries/`.
- `flags_*.sh` — bookkeeping:
  - `flags_check.sh` confirms the required variables exist;
  - `flags_derived.sh` computes derived keys and the error catalog;
  - `flags_save_old.sh` / `flags_recover_old.sh` save and restore the
    system variables Cocoa modifies;
  - `flags_set_new.sh` exports Cocoa's versions of them;
  - `flags_impl_unset_keys.sh` unsets every key Cocoa invents;
  - `flags_miniconda_installation.sh` / `flags_manual_installation.sh` set
    the compiler and library flags of a conda or a manual installation.
- project helpers — `create_link_all_projects.sh` /
  `delete_link_all_projects.sh` create and remove the symlinks (filesystem
  entries that point at another path) exposing each project inside cobaya.
  Both call `managed_links.py`, which creates only a missing link and
  removes a link only when its name and target match a layout Cocoa
  manages, including a package folder named by an earlier `*_NAME` key. The
  exception is `AXION_HMCODE_NAME`, which names the link as well as its
  target. Before changing it, run plain stop at an idle checkout with the
  old value still active. Otherwise stop keeps the old link and lists it for
  a check once nothing else uses the checkout. If a real file or a
  different link occupies the path, start reports the conflict and leaves
  the entry in place. `start_all_projects.sh` runs each
  project's own start script. Stop handles the links directly. `compile_all_projects.sh` compiles them, while
  `setup_cosmolike_projects.sh` and `setup_private_projects.sh` fetch them.

The `test/` folder holds offline tests that read or run every script here
([test/README.md](test/README.md)).

Every script here is sourced, never executed. `source script.sh` runs the
file's commands inside the current shell, so the script can create, change,
and delete variables in that shell. `bash script.sh` runs the commands in a
child process instead; every variable it sets vanishes when the child ends.
Cocoa scripts must export paths and keys that outlive them, and only
`source` can do that.

A "key" is an exported shell variable used as a setting. For example,
`export IGNORE_PYSPK_CODE=1` tells every pyspk script to skip itself. The
user-facing keys live in `set_installation_options.sh` (one folder up).

> [!NOTE]
> Because the scripts run inside the user's shell, they end with `return`,
> never `exit`. See [FAQ: Why must these scripts never call exit?](#faq-no-exit).

## Anatomy of one script: setup_pyspk.sh <a name="anatomy"></a>

`setup_pyspk.sh` downloads pyspk, a baryonic feedback model. It is one of
the shortest scripts in the folder, and every other `setup_*.sh` repeats its
structure. Reading it top to bottom teaches the whole family.

### The IGNORE guard

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
#!/bin/bash
# ------------------------------------------------------------------------------
# setup_pyspk.sh: download pyspk (the SP(k) baryonic feedback model).
#
# Sourced, never executed (only `source` keeps its environment changes).
(...)
# ------------------------------------------------------------------------------
if [ -n "${IGNORE_PYSPK_CODE:-}" ]; then
  return 99
fi
```

`[ -n "..." ]` tests "is this string non-empty". The suffix `:-` inside
`${IGNORE_PYSPK_CODE:-}` means "expand to empty when the variable is unset",
so the test also works in a shell where the user has turned on `set -u`
(reading an unset variable is then an error). Cocoa's own debug mode,
`COCOA_OUTPUT_DEBUG=1`, runs the scripts with `set -exo pipefail`, which
does not include `set -u`.

When the user has set the IGNORE key, the script returns 99, the agreed
code for "skipped on purpose". The runner treats 99 as neither success nor
failure.

### The ROOTDIR guard and flags_check

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
if [ -z "${ROOTDIR:-}" ]; then
  source start_cocoa.sh || { pfail 'ROOTDIR'; return 1; }
fi

# parenthesis = run in a subshell
( source "${ROOTDIR:?}/installation_scripts/flags_check.sh" ) || return 1;
```

`ROOTDIR` is the absolute path of the `Cocoa/` folder; `start_cocoa.sh`
exports it along with every other key. `[ -z ... ]` tests "is this string
empty": when `ROOTDIR` is missing, the user sourced this script directly in
a fresh shell, so the script starts a Cocoa session itself. This guard is
what makes single-package reinstalls work, and it is why a direct source
must happen from the `Cocoa/` folder (the path `start_cocoa.sh` is relative).

The parentheses on the next line create a subshell: a child copy of the
shell. `flags_check.sh` runs there, so the helper function it defines never
reaches the caller; only its return status comes back. The check confirms
that `PYTHON3`, `PIP3`, the compiler variables, `CMAKE`, and `GIT` are all
defined before any real work starts.

### The cleanup trio

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
# unset_env_vars: forget every variable the body defines. Sourced scripts
# share the caller's shell, so anything not unset here would leak into the
# user's environment. cdroot returns to the directory the user launched from.
unset_env_vars () {
  unset -v URL CCIL ECODEF FOLDER PACKDIR PYSPK_REQUESTED_REF
  cdroot || return 1;
}

# unset_env_funcs: forget every helper function defined below (functions leak
# into the user's shell exactly like variables).
unset_env_funcs () {
  unset -f gitclone gitfetch
  unset -f cdfolder cpfolder error cpfile
  unset -f unset_env_funcs
  cdroot || return 1;
}

# unset_all: the single cleanup entry point: variables, then functions, then
# itself.
unset_all () {
  unset_env_vars
  unset_env_funcs
  unset -f unset_all
  cdroot || return 1;
}
```

This is the price of sourcing: every variable (`unset -v`) and every
function (`unset -f`) the script defines stays in the user's shell unless
the script removes it before returning. Each script therefore carries its
own list of names to forget.

If a new variable or function is added to the body, its name must be
added to the matching list. `unset_all` runs both
lists and then deletes itself.

### The error contract

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
# error: print which step failed (fail_script_msg names this script and the
# message) and run the FULL cleanup. A call site whose helper already routes
# through error() therefore uses plain `|| return 1`; adding another unset_all
# there would run the cleanup twice.
error () {
  fail_script_msg "$(basename "${BASH_SOURCE[0]}")" "${1}"
  unset_all || return 1
}
```

`error()` does two jobs at once: it prints which step failed, and it runs
the full cleanup. That single fact fixes the shape of every failure path in
the body:

- a helper whose own failure path calls `error()` (such as `cdfolder`
  below) is called with plain `|| return 1`, because by the time control
  returns, the cleanup already ran;
- a direct command (git, pip, tar) is called with
  `|| { error "MESSAGE"; return 1; }`, because nothing else will report or
  clean up for it;
- `ptop`/`pbottom` (the banner printers, described below) keep
  `|| { unset_all; return 1; }`, because they do not route through
  `error()`.

Mixing these up has a visible symptom: calling `unset_all` after a helper
that already called `error()` prints `unset_all: command not found`, since
the first cleanup deleted the function.

> [!TIP]
> If that message appears while editing a script, see
> [FAQ: What does `unset_all: command not found` mean?](#faq-unset-all-twice).

### The body: names first

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
unset_env_vars || return 1

CCIL="${ROOTDIR:?}/../cocoa_installation_libraries"

# E = EXTERNAL, CODE, F=FOLDER
ECODEF="${ROOTDIR:?}/external_modules/code"

URL="${PYSPK_URL:-"https://github.com/jemme07/pyspk.git"}"

FOLDER="${PYSPK_NAME:-"pyspk"}"

PACKDIR="${ECODEF:?}/${FOLDER:?}"
ptop "INSTALLING BARYONIC PYSPK FEEDBACK MODELS" || { unset_all; return 1; }
```

The body starts by clearing its own names (a leftover from an earlier run
must not survive) and then defines every path it will use. Two parameter
expansions carry the safety rules of the whole folder:

- `${VAR:?}` expands to the value of `VAR`, but if `VAR` is unset or empty
  the command fails with an error message instead of expanding. Every
  destructive command uses it: `rm -rf "${PACKDIR:?}"` can never become
  `rm -rf /` through an unset variable, because the expansion aborts first.
- `${PYSPK_URL:-"https://..."}` expands to `PYSPK_URL` when the user set
  it, and to the written default otherwise. The user can point a package at
  a fork by exporting one key, without touching the script.

`ptop` prints a colored banner announcing the step; `pbottom` later prints
the matching "DONE" banner with identical text. Both come from
`flags_derived.sh`.

### Downloading only when needed

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
if [ -n "${OVERWRITE_EXISTING_PYSPK_CODE:-}" ]; then
  rm -rf "${PACKDIR:?}"
fi

if [ ! -d "${PACKDIR:?}" ]; then
  cdfolder "${ECODEF:?}" || return 1;
  gitclone "${PACKDIR:?}" "${URL:?}" --depth ${GIT_CLONE_MAXIMUM_DEPTH:-1000} \
    --recursive --no-single-branch \
    >>${OUT1:?} 2>>${OUT2:?} || { error "${EC15:?}"; return 1; }
fi
```

The two guards make a second run harmless. Without the OVERWRITE key, an
existing clone is kept: the script then checks out the pinned revision,
fetching it only if the clone lacks it. With the key, the old clone is
deleted first (`rm -rf` on a `:?`-guarded path) and downloaded again.
`gitclone` retries a failed network clone in a temporary sibling directory,
then moves the successful clone to `PACKDIR`. By default the key is set: `start_cocoa.sh` reads
`flags_derived.sh`, which exports `OVERWRITE_EXISTING_ALL_PACKAGES=1`, and
that cascade sets `OVERWRITE_EXISTING_PYSPK_CODE`. A second run therefore
downloads the package again unless the user unsets the key.

The clone line shows two more folder-wide conventions:

- `>>${OUT1:?} 2>>${OUT2:?}` appends the command's normal output to `OUT1`
  and its error output to `OUT2`. Both are chosen by `flags_derived.sh`:

  [Adapted from installation_scripts/flags_derived.sh]

  ```bash
  if [ -z "${COCOA_OUTPUT_VERBOSE}" ]; then
    export OUT1="/dev/null"; export OUT2="/dev/null"
  ```

  With `COCOA_OUTPUT_VERBOSE` set, they point at the terminal instead.
  Scripts never hardcode `/dev/null`; they route through these variables so
  one key controls the verbosity of every step.

- `"${EC15:?}"` is an entry in the error catalog, a numbered list of
  standard failure messages exported by `flags_derived.sh`:

  [Adapted from installation_scripts/flags_derived.sh]

  ```bash
  export EC15="GIT CLONE"

  export EC16="GIT CHECKOUT"
  ```

  A script that needs a new message adds the next `EC<N>` to the catalog
  and references it as `"${EC<N>:?}"`, instead of inventing free text at
  the call site. The catalog keeps failure output uniform and searchable.

### Pinning: the URL / NAME / version trio

Every external repository is "pinned": fixed to one exact version, so every
Cocoa installation is identical. A pin is three keys in
`set_installation_options.sh`: the URL, the folder NAME, and exactly one of
`GIT_COMMIT` / `GIT_BRANCH` / `GIT_TAG`. Here is the pyspk block in its
shipped state (the IGNORE key ships commented, meaning the package installs
by default):

[Adapted from set_installation_options.sh]

```bash
#export IGNORE_PYSPK_CODE=1
(...)
export PYSPK_URL="https://github.com/jemme07/pyspk.git"
export PYSPK_GIT_COMMIT="50737f9295fee75ef2fe97e4bdd284134ed0d474"
export PYSPK_NAME="pyspk"
```

The setup script resolves the requested ref, fetching only when the
clone lacks it. Its `if`/`elif` chain sets the precedence rule: COMMIT beats BRANCH beats TAG. An
accidentally exported `PYSPK_GIT_BRANCH="main"` therefore overrides a TAG
pin and silently unpins the package, which is why exactly one of the three
should ever be active.

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
PYSPK_REQUESTED_REF=""
if [ -n "${PYSPK_GIT_COMMIT:-}" ]; then
  PYSPK_REQUESTED_REF="${PYSPK_GIT_COMMIT}"
elif [ -n "${PYSPK_GIT_BRANCH:-}" ]; then
  PYSPK_REQUESTED_REF="origin/${PYSPK_GIT_BRANCH}"
elif [ -n "${PYSPK_GIT_TAG:-}" ]; then
  PYSPK_REQUESTED_REF="refs/tags/${PYSPK_GIT_TAG}"
fi

if [ -n "${PYSPK_REQUESTED_REF}" ]; then
  if ! "${GIT:?}" cat-file -e "${PYSPK_REQUESTED_REF}^{commit}" 2>/dev/null; then
    gitfetch >>${OUT1:?} 2>>${OUT2:?} || { error "PYSPK GIT FETCH"; return 1; }
  fi
  if [ -n "${PYSPK_GIT_COMMIT:-}" ]; then
    "${GIT:?}" checkout --detach "${PYSPK_GIT_COMMIT}" \
      >>${OUT1:?} 2>>${OUT2:?} || { error "${EC16:?}"; return 1; }
  elif [ -n "${PYSPK_GIT_BRANCH:-}" ]; then
    "${GIT:?}" checkout -B "${PYSPK_GIT_BRANCH}" "${PYSPK_REQUESTED_REF}" \
      >>${OUT1:?} 2>>${OUT2:?} || { error "${EC16:?}"; return 1; }
  else
    "${GIT:?}" checkout --detach "${PYSPK_REQUESTED_REF}" \
      >>${OUT1:?} 2>>${OUT2:?} || { error "${EC16:?}"; return 1; }
  fi
fi
```

### The ending: return 55

[Adapted from installation_scripts/setup_pyspk.sh]

```bash
cdfolder "${ROOTDIR:?}" || return 1;

pbottom "INSTALLING BARYONIC PYSPK FEEDBACK MODELS" || { unset_all; return 1; }
(...)
unset_all || return 1
(...)
return 55; # why this odd number? Setup_cocoa will cache this installation only
```

The last line of every setup and compile script is `return 55`, the agreed
code for "ran to the very end". The one exception is
`compile_all_projects.sh`: the runner calls it on every compile and never
caches it. The runner records success only on 55, so a
script that stops early (a closed terminal in the middle of a git clone
leaves `PACKDIR` present but corrupted) is run again next time. Any return
value reaching the runner other than 55 or 99 counts as failure.

## The compile side: compile_pyspk.sh <a name="compile_side"></a>

`compile_pyspk.sh` repeats the same skeleton (IGNORE guard, ROOTDIR guard,
flags_check, cleanup trio, `error()`, `return 55`) and differs only in its
body: instead of cloning, it installs the already-downloaded clone into
Cocoa's private Python environment.

[Adapted from installation_scripts/compile_pyspk.sh]

```bash
PLIB="${ROOTDIR:?}/.local/lib/python${PYTHON_VERSION:?}/site-packages"
(...)
rm -rf "${PACKDIR:?}/build/"
rm -rf "${PLIB:?}"/pyspk/
rm -rf "${PLIB:?}"/pyspk-*
(...)
#prevent all compile_XXX.sh from using the internet (run @compute nodes)
#FROM: https://github.com/pypa/pip/issues/12050
#That is why we use --no-dependencies --no-index --no-build-isolation
(
  env CXX="${CXX_COMPILER:?}" CC="${C_COMPILER:?}" \
    ${PIP3:?} install "${PACKDIR:?}" \
      --no-dependencies \
      --prefix="${ROOTDIR:?}/.local" \
      --no-index \
      --no-build-isolation
) >>${OUT1:?} 2>>${OUT2:?} || { error "${EC3:?}"; return 1; }
```

`.local` is a Python virtual environment (a private folder of Python
packages and executables) that `setup_cocoa.sh` creates inside `Cocoa/`.
Installing there, instead of into the conda environment, keeps every Cocoa
package in one deletable folder and lets Cocoa pin versions independently
of conda. The `rm` lines above delete any previous build first, so a
recompile starts clean.

Each pip flag closes one door to the network or to version drift:

- `--no-dependencies`: install only this package; do not resolve or fetch
  its dependencies (they are pre-seeded, pinned, by
  `setup_pip_core_packages.sh`).
- `--prefix="${ROOTDIR:?}/.local"`: install into Cocoa's private
  environment.
- `--no-index`: never contact PyPI.
- `--no-build-isolation`: build with the packages already installed instead
  of downloading a fresh build environment.

> [!TIP]
> For the reasoning behind the offline rule, see
> [FAQ: Why do compile scripts never use the internet?](#faq-compile-offline).

## How a full installation runs <a name="full_installation"></a>

`setup_cocoa.sh` and `compile_cocoa.sh` each hold bash arrays listing the
scripts to run, grouped as `CORE`, `THEORY`, `ML`, `LIKELIHOOD`, and (for
setup) `DATA` and `COSMOLIKE`:

[Adapted from setup_cocoa.sh]

```bash
declare -a THEORY=("setup_hyrec2.sh"
                   "setup_cosmorec.sh"
                   "setup_camb.sh"
(...)
                   "setup_pyspk.sh"
                   "setup_bcemu.sh"
                   "setup_fbre.sh"
                   "setup_baccoemu.sh"
                  )
```

The groups are concatenated into one `SCRIPTS` array, and a loop sources
each entry in a subshell, recording the outcome in a cache: a text file
with one line per script, `1` for finished and `0` for pending
(`.setup_local_packages.txt` in `Cocoa/` for setup,
`.local/compile_local_packages.txt` for compile).

The runner rebuilds the
cache from zeros whenever its length stops matching the script list, so
adding or removing a list entry is safe.

[Adapted from setup_cocoa.sh]

```bash
for (( i=0; i<${#SCRIPTS[@]}; i++ ));
do
(...)
  [[ "${CACHE[i]}" -eq 1 ]] && continue
(...)
    ( source "${ROOTDIR:?}/installation_scripts/${SCRIPTS[$i]}" )
(...)
  rc=$?

  if [[ ${rc:?} -eq 55 ]]; then
    CACHE[i]=1
    save_cache
  elif [[ ${rc:?} -eq 99 ]]; then
    continue
```

The three return codes of the anatomy section meet here: `55` marks the
script finished in the cache, `99` (skipped by an IGNORE key) leaves the
cache at `0` without complaint, and anything else reports a failure. The
runners also accept one mode option (`--soft`, `--hard`, `--aggressive`,
and for setup `--extreme` and `--purge`) that resets the cache entries of
whole groups to force a redo.

To redo a single package, skip the runner and source its scripts directly
([FAQ: How do I install or redo a single package?](#faq-single-package)).

> [!TIP]
> If a rerun of the runner skips a package you expected it to redo, see
> [FAQ: Why did my second run skip a package?](#faq-cache-skip).

## Environment hygiene <a name="hygiene"></a>

Cocoa's goal: after `source stop_cocoa.sh`, the shell is indistinguishable
from the shell before `source start_cocoa.sh`. Three mechanisms divide the
work, and every variable belongs to exactly one of them.

**1. Per-script unsets.** The cleanup trio of the anatomy section: names a
script defines for its own use live only until its `unset_all`.

**2. The unset catalog.** Keys that deliberately survive across scripts
until stop (everything from `set_installation_options.sh`,
`flags_derived.sh`, and `start_cocoa.sh`) are unset in one place,
`flags_impl_unset_keys.sh`. `stop_cocoa.sh` sources it, and so does
`set_installation_options.sh` before it sets any key, so a Cocoa key
exported in the shell before `start_cocoa.sh` is cleared. The file is kept
in case-insensitive alphabetical order, variables then functions, so a
missing or duplicated key stands out on inspection; a new key is inserted
at its position, never appended.

[Adapted from installation_scripts/flags_impl_unset_keys.sh]

```bash
# Variables
unset -v ACTDR4_GIT_BRANCH
unset -v ACTDR4_GIT_COMMIT
unset -v ACTDR4_GIT_TAG
unset -v ACTDR4_NAME
unset -v ACTDR4_URL
```

**3. Save and recover.** Variables that already exist in the system and
that Cocoa merely modifies (`PATH`, `PYTHONPATH`, `LD_LIBRARY_PATH`,
`OMP_NUM_THREADS`, compiler flags, and their kin) must not be unset: that
would destroy the user's own values. Instead, `flags_save_old.sh` (sourced
by `start_cocoa.sh`) copies each into an `OLD_` twin before Cocoa touches
it, writing the sentinel value `"x"` (a marker chosen to mean "this
variable did not exist") when there is nothing to save:

[Adapted from installation_scripts/flags_save_old.sh]

```bash
if [ -n "${PYTHONPATH}" ]; then
  export OLD_PYTHONPATH=$PYTHONPATH
else
  export OLD_PYTHONPATH="x"
fi
```

`flags_recover_old.sh` (sourced by `stop_cocoa.sh`) reverses it: restore
the saved value, or unset the variable when the twin holds the sentinel,
and drop the `OLD_` copy either way:

[Adapted from installation_scripts/flags_recover_old.sh]

```bash
if [ -n "${OLD_PYTHONPATH}" ]; then
  if [ "${OLD_PYTHONPATH}" != "x" ]; then
    export PYTHONPATH=$OLD_PYTHONPATH 
  else
    unset PYTHONPATH
  fi
  unset OLD_PYTHONPATH
fi
```

The two files mirror each other block for block: a variable added to one
must be added to the other.

## Adding a new package <a name="new_package"></a>

New scripts are created by copying an existing one (`setup_pyspk.sh` and
`compile_pyspk.sh` are clean models) and renaming the package-specific
parts. Never invent new structure: the repetition of the skeleton across
all the scripts in this folder is a design decision, made so each script
reads top to bottom on its own, and it must not be refactored into shared
helper files. The checklist, with pointers:

1. Keys in `set_installation_options.sh`: an `IGNORE_XXX_CODE` key plus the
   URL / NAME / version-pin trio, in the matching section.
2. `flags_impl_unset_keys.sh`: one `unset -v` line per new key, each
   inserted at its alphabetical position.
3. `flags_derived.sh`: an `OVERWRITE_EXISTING_XXX_CODE=1` line inside the
   `OVERWRITE_EXISTING_ALL_PACKAGES` cascade, when the script honors an
   OVERWRITE key.
4. Runner lists: the new `setup_XXX.sh` in the matching `setup_cocoa.sh`
   array, and the new `compile_XXX.sh` (if one exists) in
   `compile_cocoa.sh`.
5. `Cocoa/.gitignore`: an entry for the clone destination
   (`external_modules/code/<name>`), so `git add --all` never stages the
   cloned repository. Also ignore `projects/*.clone.*/` and
   `external_modules/code/*.clone.*/` while a new checkout is prepared.
6. `setup_pip_core_packages.sh`: each runtime Python dependency of the
   package in the `PIPCP` list, with an exact `==` version; a
   `pip install --dry-run` of the whole list must not upgrade a package
   that is already pinned.
7. Register the package's Cobaya likelihood or theory folder in
   `managed_links.py`, when the package provides one. A theory package
   cloned directly into `external_modules/code` needs one tuple in
   `DIRECT_THEORY_PACKAGES`: its NAME key, the folder name Cobaya sees, the
   default clone folder and its IGNORE key. Any other layout needs an entry
   in the list of external links. `start_cocoa.sh` then creates the link,
   also before the package is installed, and a plain stop typed by the user
   removes it.
8. The [tests](test/README.md) pick up the new scripts by themselves; run
   them before committing.

## Appendices about the installation scripts <a name="appendix"></a>

<a name="faq-single-package"></a>
### FAQ: How do I install or redo a single package?

Source the package's two scripts by hand instead of running the whole
installation. The example redoes pyspk.

**Step :one:**: From the repository's root folder, activate the Cocoa Conda
environment, go to the `Cocoa` folder and load Cocoa's settings.

```bash
conda activate cocoa
cd Cocoa
source start_cocoa.sh
```

**Step :two:**: (optional) `start_cocoa.sh` sets every overwrite key, so
the setup script of Step :three: deletes the package's folder and
downloads it again. To keep an existing download, and any local edits in
it, unset the package's key for this shell.

```bash
unset OVERWRITE_EXISTING_PYSPK_CODE
```

**Step :three:**: Source the setup script, then the compile script.

```bash
source installation_scripts/setup_pyspk.sh
source installation_scripts/compile_pyspk.sh
```

**Step :four:**: Leave Cocoa. Both commands below also clear the
overwrite key.

- If another terminal, a running chain or a queued or requeued job may
  still use this checkout, keep its links.

  ```bash
  source stop_cocoa.sh --preserve-links
  ```

- If nothing else uses the checkout, the plain command also removes the
  links that Cocoa manages.

  ```bash
  source stop_cocoa.sh
  ```

<a name="faq-compile-offline"></a>
### FAQ: Why do compile scripts never use the internet?

Compilation often happens on the compute nodes of a cluster, and compute
nodes frequently have no outbound network access. A compile script that
downloaded anything would work on a laptop and die on the cluster, in the
middle of a long installation.

The split is therefore strict: every
download (git clone, wget, pip index access, and emulator model files that
a package would otherwise fetch on first use) happens in `setup_*.sh` or
`unxv_*.sh`, and `compile_*.sh` only builds what is already on disk. The
pip flags `--no-dependencies --no-index --no-build-isolation` enforce the
rule mechanically: with them, pip cannot contact an index even by accident.

<a name="faq-cache-skip"></a>
### FAQ: Why did my second run skip a package?

The first run finished that package's script, the script returned 55, and
the runner wrote a `1` on its line in the cache file
(`.setup_local_packages.txt` for setup,
`.local/compile_local_packages.txt` for compile). On the next run the loop
sees the `1` and moves on. That is the intended behavior: it lets an
interrupted installation resume where it stopped instead of repeating hours
of finished work.

A script that was interrupted keeps its `0`, because only
the `return 55` on the script's last line reports completion; a half-made
clone or build is redone on the rerun. To force a redo of a finished
package, source its scripts directly
([FAQ: How do I install or redo a single package?](#faq-single-package)),
or pass a mode option such as `--soft` to the runner to reset a whole group.

<a name="faq-no-exit"></a>
### FAQ: Why must these scripts never call exit?

A sourced script runs inside the user's shell. `exit` terminates the
current shell process, so an `exit` in a sourced script closes the user's
terminal session (or kills the batch job) instead of stopping the script.
`return` stops only the sourced file and hands a status code to the
caller.

The one `exit` in this codebase proves the rule: the runners,
`start_cocoa.sh` and `stop_cocoa.sh` begin with a guard that detects being
executed rather than sourced, and only in that case, in a child process where `exit` is
harmless, do they call it:

[Adapted from start_cocoa.sh]

```bash
if [[ ! "${BASH_SOURCE[0]}" != "$0" ]]; then
  FILE="$(basename ${BASH_SOURCE[0]})"
  MSG="\033[0;31m ${FILE} must be sourced (not executed as program)"
  MSG2=", e.g.: \n source ${FILE}\033[0m"
  echo -e "${MSG}${MSG2}"
  unset FILE MSG MSG2
  exit 1
fi
```

`BASH_SOURCE[0]` is the file being read; `$0` is the name of the running
program. They differ when the file is sourced and match when it is
executed, so this branch runs only in the executed (child-process) case.
The guard exists because an executed installation script would run all its
commands and change nothing in the user's shell, a silent no-op that is
harder to debug than this refusal.

<a name="faq-unset-all-twice"></a>
### FAQ: What does `unset_all: command not found` mean?

The cleanup ran twice. `error()` already calls `unset_all`, and `unset_all`
ends by deleting itself (`unset -f unset_all`). A call site written as
`cdfolder "${PACKDIR:?}" || { unset_all; return 1; }` therefore fails a
second time inside the failure path: `cdfolder` routed through `error()`,
the cleanup ran and erased the function, and the explicit `unset_all` finds
nothing to call.

The fix is the contract from the anatomy section: helpers
that route through `error()` get plain `|| return 1`; only direct commands
and `ptop`/`pbottom` name the cleanup themselves.

<a name="faq-nfs-gpfs"></a>
### FAQ: What changes when Cocoa is installed on NFS or GPFS?

Many clusters keep home, project and scratch folders on a shared file
system, NFS or GPFS. Python translates each module it imports into
bytecode, a simpler form that its interpreter runs. It normally saves that
bytecode in a small `.pyc` file for the next import. On a shared file
system, each of these files is read and written over the network.

On such a file system, Cocoa never asks pip or Python to write new `.pyc`
files into its installation. During Slurm jobs, Python writes them only
into memory, as the
[FAQ on Slurm jobs](#faq-nfs-gpfs-jobs) explains. The commands stay the
same, and `setup_cocoa.sh`, `compile_cocoa.sh` and `start_cocoa.sh` need
no option.

This concerns Python bytecode only. Compiled libraries, such as the `.so`
files of CAMB, CLASS or NumPy, are built and installed as on any other file
system. The Cosmolike project libraries are built in memory and then
installed, as the [FAQ on project libraries](#faq-nfs-gpfs-projects)
explains.

> [!Warning]
> Installing or compiling replaces files in `.local` that running programs
> read. Run `setup_cocoa.sh`, `compile_cocoa.sh` or a single setup or
> compile script only when no running, queued or requeued job and no other
> terminal depends on this installation.

**Detection.** On Linux, Cocoa reads the file system type of `.local`, or of
the `Cocoa` folder before `.local` exists. Only the types `nfs`, `nfs4` and
`gpfs` select this installation. Any other type, a failed check and macOS
keep the ordinary installation. Installations on a local disk or on another
file system therefore do not change.

**Installation.**

- `setup_cocoa.sh` creates `.local` from the pip and setuptools wheels that
  ship with Python, without compiling them. If the creation stops halfway,
  a `.bootstrap_pending` file stays in `.local`, and the next run completes
  it.
- Every pip install of setup and compile runs with `--no-compile`.
  PolyChord, Velocileptors and the Planck likelihood are installed without
  new `.pyc` files, and CLASS is built without them.
- Wheels are installed unchanged. An official wheel may already contain
  `.pyc` files. These files are part of the package, and Cocoa keeps them.
  Files that Conda installed also stay as they are.
- At the end of `setup_pip_core_packages.sh`, after all its pip installs
  succeed, Cocoa compiles the installed core packages once, in memory, from
  their package records. It saves the result as one archive in `.local`.
  The machine-learning packages are included when they are installed.
- A new archive replaces the old one only after it is complete and checked.
  An interrupted or failed build therefore leaves the previous archive in
  use. If the build fails, the installed packages stay, and setup prints a
  warning.

If the core pip script stops with "another core installation is active or
its lock remains", see the [FAQ on that message](#faq-pip-core-lock).

**Reruns.** On NFS or GPFS, a plain rerun of `setup_cocoa.sh` keeps the pip
packages that are already installed. To reinstall them, for example to
repair a damaged package, rerun `setup_cocoa.sh` with `--aggressive`,
`--extreme` or `--purge`. These modes also redo other parts of the
installation, as the notes on rerunning `setup_cocoa.sh` in the main README
describe. They are modes of `setup_cocoa.sh` only. The core pip script
takes no options. When it runs on its own, it keeps the installed package
groups and installs only the groups that are missing.

**Machine-learning packages.** Cocoa installs them by default.
`set_installation_options.sh` leaves them out only when
`IGNORE_EMULATOR_GPU_PIP_PACKAGES` is set and CosmoPower, EMULTRF and
Nautilus are all switched off too, with `IGNORE_COSMOPOWER_CODE`,
`IGNORE_EMULTRF_CODE` and `IGNORE_NAUTILUS_SAMPLER_CODE`. To add them to
such an installation, first make sure that no running, queued or requeued
job and no other terminal depends on it. Then comment out
`IGNORE_EMULATOR_GPU_PIP_PACKAGES` in `set_installation_options.sh` and run
the two steps below. The core pip script installs the packages and rebuilds
the archive with them.

**Step :one:**: Activate the Conda environment that this Cocoa installation
uses, the one that was active when `setup_cocoa.sh` ran. Then go to the
`Cocoa` folder and load Cocoa's settings.

```bash
source start_cocoa.sh
```

**Step :two:**: Install the packages and rebuild the archive.

```bash
source installation_scripts/setup_pip_core_packages.sh
```

<a name="faq-nfs-gpfs-jobs"></a>
### FAQ: How do Slurm jobs use the bytecode cache on NFS or GPFS?

In a login shell, Python reads the `.pyc` files that Conda installed but
writes none. It compiles the packages in `.local` in memory at every start.
For notebooks and long work, use a Slurm job, where the compiled files stay
in memory for the whole job.

**In a Slurm job.**

- Starting Cocoa prepares a private folder in the memory of each compute
  node of the job, `/dev/shm/cocoa-pyc-<uid>-<job id>-<path key>`, filled
  from the archive. The path key is a short checksum of the `.local` path,
  so two Cocoa installations used in one job get separate folders.
- Python then reads compiled files there and writes new ones only there.
  When the archive is missing or damaged, the folder starts empty, and
  Python fills it on first import.
- In a job on several nodes, start Cocoa in the batch script before
  `mpirun` or `srun` launches the ranks, so the folder is prepared on every
  node. If Cocoa cannot prepare and check the folder on every node, Python
  runs without writing `.pyc` files.
- A batch script that inherits an active Cocoa from the terminal that
  submitted it prepares the same folder through
  `flags_derived.sh --functions-only`.
- While such a checkout is active, Cocoa sets aside a `PYTHONPYCACHEPREFIX`
  of the user, with a message, and stop restores it.

**MPI ranks.** Cocoa passes its choice to Python in one environment
variable. `PYTHONPYCACHEPREFIX` names the folder when it is ready, and
`PYTHONDONTWRITEBYTECODE=1` stops all writes when it is not. Every rank
needs the same variable. If the launcher or the site filters the
environment of the ranks, forward whichever of the two the shell exports,
for example with OpenMPI's `-x PYTHONPYCACHEPREFIX`.

**Removing the folder.**

- If the shell that created the folder has no `EXIT` trap yet, Cocoa sets
  one. That trap removes the folder on each node when the shell exits.
- A second start in the same job reuses the folder and leaves its removal
  to the first. Stop changes only the shell's settings.
- If the shell already has an `EXIT` trap, Cocoa keeps that trap, prints a
  message and sets no trap of its own. The folder then stays in the memory
  of each node. This also happens when an earlier start of another Cocoa
  installation in the same shell set the trap.
- A trap that the script sets after starting Cocoa replaces Cocoa's trap,
  and the folder stays as well.
- A forced kill, a time limit or a cancellation can stop the job before the
  trap runs. The folder can then stay in the memory of that node.

The cache holds bytecode only. Python still checks each source file on the
shared file system before it uses a cached file, and the results are the
same with or without the cache.

<a name="faq-pip-core-lock"></a>
### FAQ: What does "another core installation is active or its lock remains" mean?

This message comes from `setup_pip_core_packages.sh` on NFS or GPFS. The
script allows one core installation at a time. It creates the lock folder
`.local/.pip-core-install` when it starts and removes it when it ends. A
second run that finds this folder stops with the message.

A run that stops before its cleanup, for example after a forced kill, can
leave one of two lock folders in `.local`. Table 1 lists them and what each
one does to the next run.

**Table 1.** The two lock folders, the script that leaves each one, and its
effect on the next run.

| Lock folder | Left by | Effect on the next run |
| --- | --- | --- |
| `.pip-core-install` | `setup_pip_core_packages.sh` | stops with this message and installs nothing |
| `.cocoa-cache-publisher` | the archive build | installs the packages, but cannot refresh the archive |

The archive build handles the termination signal SIGTERM. It removes its
temporary files and its lock before it exits. A forced kill (SIGKILL)
cannot be handled, so it can leave the lock behind.

Each lock folder holds a file `owner` with the host, the process number,
the job and the start time. Remove a lock only after confirming that this
process has ended. Remove the `owner` file first, then the empty folder.

The `.bootstrap_pending` file is not a lock. The next `setup_cocoa.sh`
completes `.local` and removes it.

<a name="faq-nfs-gpfs-projects"></a>
### FAQ: How are the project libraries built on NFS or GPFS?

Each Cosmolike project compiles one library, such as
`projects/lsst_y1/interface/cosmolike_lsst_y1_interface.so`. On NFS or
GPFS, `compile_all_projects.sh` builds these libraries in a temporary
folder in memory, in `/dev/shm`, and then installs them. `compile_cocoa.sh`
runs `compile_all_projects.sh` for its project phase. A project's own
compile script, such as `projects/lsst_y1/scripts/compile_lsst_y1.sh`,
still builds in the project folder.

The build runs these steps.

1. Make one temporary build folder for the run.
2. Copy the shared headers and sources into it once.
3. Copy the interface folder of each enabled project into a clean folder
   of its own.
4. Build the projects one after another, each in its folder.
5. Copy each finished library to a temporary file beside the installed one,
   and check the copy.
6. Remove the build folder, then load each copy in a separate Python
   process.
7. Rename each copy over the installed library.

The shared inputs of step 2 are the headers in `.local/include`, Armadillo
among them, the Conda, NumPy and pybind11 headers, and the Cosmolike Core
sources. Step 3 copies the project's own headers too, but no `.o` or `.so`
file. Each project builds with its own `MakefileCosmolike` and compile
script. No object file is shared between projects, so each library keeps
its own state. Programs and libraries in `.local` and in the Conda
environment stay where they are installed. On Linux, the file names that
the compiler stores in a library, such as those in Cosmolike's log
messages, name the installed files.

Steps 2 and 3 copy the files with `tar`. The file names are split into as
many lists as make jobs (`MAKE_NUM_THREADS`), at most eight, and each list
has its own `tar`. A link in a copied folder must point to a file inside
that folder. Any other link, or a link without a target, stops the copy.

Each rename replaces one library in one step. A failure before step 7
leaves every installed library unchanged. The renames are not one step for
the whole set, so a failure during step 7 can leave some libraries new and
others old. Run the build only when no running, queued or requeued job and
no other terminal depends on this installation.

`compile_all_projects.sh` builds each project in its own folder, as on
other file systems, when the build in memory cannot run. The causes are a
`/dev/shm` that is not a file system in memory, less than 1 GiB of memory
left for temporary files, a project that the build does not know or whose
folder has another name than its default, an unset `CONDA_PREFIX`, NumPy or
pybind11 missing from the `.local` Python, and any problem in steps 1 to 3,
such as a header that cannot be copied. `project_build.sh` prints the
reason, and the script then prints a warning.

A project whose `interface` folder or installed library is a link stops the
script with an error before step 1, so the link and its target stay as they
are. From step 4 on, a compile error or a failed check stops the script
with an error. Before step 7, the message says that the previous libraries
were kept and do not contain your changes. During step 7, it asks you to
check the project folders.

The build folder is separate from the bytecode folders of Slurm jobs. The
build removes it when it ends. On the termination signal SIGTERM, from
Slurm or from `kill` on the bash process of `project_build.sh` alone, the
build first stops the compilers of the running project and then tries to
remove the folder. SIGHUP and Ctrl-C (SIGINT) do the same. A
forced kill (SIGKILL) can leave the build folder in `/dev/shm` and a hidden
temporary copy beside a library.
