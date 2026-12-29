# Tests of the installation scripts

# Contents

1. [What these tests check](#overview)
2. [Running the tests](#running)
3. [The test files](#files)
4. [Appendices about the installation tests](#appendix)
   1. [FAQ: A check fails on a script I did not change. Why?](#faq-shared)
   2. [FAQ: What do I add when I add a package?](#faq-new-package)

## What these tests check <a name="overview"></a>

The installation scripts in the [folder above](../README.md) repeat the
same structure on purpose, so each script reads and runs on its own. The
cost of that choice is that a fix can reach one copy and miss the others.
These tests read or run every script, so a missed copy shows up.

They check three kinds of things:

- **Rules every script follows**, read from the text without running
  anything: no `exit` in a sourced script, `return 55` at the end, the skip
  key tested first, every `rm` path guarded with `${VAR:?}`, compile scripts
  that never download, sorted unset lists that name every key, one active revision
  key per repository, every clone folder (and the folder an interrupted
  clone leaves) in `.gitignore`, exact `==` versions in the pip lists, and
  the core pip list pinning the same versions as `cocoapy311.yml`.
- **Drift between the copies**: every copy of a repeated helper (cdfolder,
  error, gitclone, ...) and of the revision block is compared with the
  others, and each setup/compile pair must name the same folder. Bash
  prints each function in one standard layout (`declare -f`), so two
  copies compare equal whenever they are the same code. A helper with a
  deliberate second form is listed, with its reason, in `test_drift.py`.
- **What a script does**, run in a temporary folder with no network: a
  skipped script leaves the shell unchanged, every copy of the Git download
  helpers retries and cleans up, pinned checkouts are reused on a rerun,
  BCemu's setup refuses to finish with a missing model file, and start and
  stop keep shared links in place while other sessions run, removing them
  only on a plain stop typed by the user. The NFS and GPFS tests install a
  small package that the test builds itself, check that the `.pyc` file it
  ships arrives unchanged, and run the bytecode archive from build to
  cleanup. They also check the memory estimate of the cache helper on
  sample cgroup files. A small checkout with two projects checks the build
  of the project libraries in one temporary folder.

No test uses the network, and a test installs a package only into a
temporary folder. Run as below, no test writes outside a temporary folder.
The one exception is the bytecode archive test on Linux, which also uses
private folders in `/dev/shm` and removes them at the end.

## Running the tests <a name="running"></a>

The tests need bash, git, GNU sed and a Python with pytest. The Cocoa Conda
environment provides GNU sed, and an installed Cocoa has pytest in its
`.local` Python. The tests do not need an active Cocoa session. The tests of
the project build also need `make` and the GNU coreutils (`realpath`,
`timeout`, `sha256sum`), which the Cocoa Conda environment provides. The
one that compiles libraries also needs a C and a C++ compiler on the `PATH`
(`cc` and `c++`), and it is skipped without them.

**Step :one:**: From the repository's root folder, activate the Cocoa Conda
environment and go to the `Cocoa` folder.

```bash
conda activate cocoa
cd Cocoa
```

**Step :two:**: Run all tests with the `.local` Python. `-B` keeps Python
from writing `__pycache__` folders, and `-p no:cacheprovider` keeps pytest
from writing its cache folder into the repository.

```bash
.local/bin/python -B -m pytest -p no:cacheprovider installation_scripts/test
```

To run one file, name it instead of the folder. Without an installed Cocoa,
use any Python that has pytest, with GNU sed first on the `PATH` (on macOS,
`/usr/bin/sed` is not GNU sed).

## The test files <a name="files"></a>

Table 1 names each test file and what it checks.

**Table 1.** The test files: each row names one file and what it checks.

| File | What it checks |
| --- | --- |
| [test_static_checks.py](test_static_checks.py) | The rules every script follows, read from the text. |
| [test_drift.py](test_drift.py) | The copies of each repeated helper and of the revision block agree, setup and compile scripts fall back to the same folder, and every function a script defines is removed again. |
| [test_skip_keys.py](test_skip_keys.py) | Each package script, sourced with its skip key, returns 99 and leaves no variable, function or folder change behind. |
| [test_setup_git_retries.py](test_setup_git_retries.py) | Every setup script's own copy of the clone and fetch helpers, against a git that fails on purpose, and every copy of the block that turns a commit, branch or tag key into a checkout. |
| [test_setup_pinned_checkout.py](test_setup_pinned_checkout.py) | `setup_pyspk.sh` and `setup_fbre.sh` against a local repository: a rerun does not fetch, a missing commit is fetched, a folder that is not a checkout fails. |
| [test_setup_bcemu.py](test_setup_bcemu.py) | `setup_bcemu.sh` with a fake package whose downloader can miss a file: the setup fails on a missing model, repairs a transient miss, and `--models-only` restores one file. |
| [test_nfs_bytecode.py](test_nfs_bytecode.py) | The NFS and GPFS installation paths with real processes. It checks a `.local` bootstrap that can run twice, a wheel whose shipped `.pyc` file arrives unchanged with no new one added, and the exact file system names. It checks the memory estimate of the cache helper on sample cgroup v2 files, with clean file cache, dirty and writeback pages, and malformed or missing `memory.stat` contents. On Linux, it also checks the bytecode archive with two builds in a row, two shells in one job, a damaged archive, `tests` folders skipped only inside a package, a `.local` reached through a link, and a build stopped by SIGTERM that leaves no lock. |
| [test_project_build.py](test_project_build.py) | The build of the project libraries in one temporary folder, with a small checkout of two projects. It checks one build folder for both projects and its removal, a separate state in each library, the installed library path stored in each library, a header of the project's own in a folder named `local.d`, the object files kept in the project folders, a renamed Cosmolike Core folder, both old libraries kept after a compile error or a missing entry point, the ordinary build after a header link without a target, an IGNORE key that leaves a project out, the cgroup v2 memory estimate on sample files, and a SIGTERM to `project_build.sh` alone, after which the build waits for the last write of a Make recipe and removes its folder. |
| [test_preserve_links.py](test_preserve_links.py) | Explicit cleanup and `--preserve-links` in temporary checkouts: concurrent starts that leave a reader undisturbed, a failed start that keeps the links, and a new project or package that appears at the right path. |

## Appendices about the installation tests <a name="appendix"></a>

### FAQ: A check fails on a script I did not change. Why? <a name="faq-shared"></a>

The checks read every script, so a failure points at the script that
breaks a rule, not at the script you edited. The message names the file,
the line and the change that fixes it. A failure in
`test_drift.py` or `test_setup_git_retries.py` usually means one script's
copy of a helper differs from the others; the message lists which files
hold which form and the lines that differ.

### FAQ: What do I add when I add a package? <a name="faq-new-package"></a>

Nothing in this folder. The tests list the `setup_*.sh` and
`compile_*.sh` files of the folder each time they run, so a new pair is
checked without being named anywhere. If a check fails on the new scripts,
the message says which rule of the skeleton is missing.
