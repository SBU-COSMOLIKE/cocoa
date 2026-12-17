# Tests of the installation scripts

# Contents

1. [What these tests check](#overview)
2. [Running the tests](#running)
3. [The test files](#files)
4. [Appendices](#appendix)
   1. [FAQ: A check fails on a script I did not change. Why?](#faq-shared)
   2. [FAQ: What do I add when I add a package?](#faq-new-package)

# What these tests check <a name="overview"></a>

The installation scripts in the [folder above](../README.md) repeat the
same structure on purpose, so each script reads and runs on its own. The
cost of that choice is that a fix can reach one copy and miss the others.
These tests read or run every script, so a missed copy shows up.

They check three kinds of things:

- **Rules every script follows**, read from the text without running
  anything: no `exit` in a sourced script, `return 55` at the end, the skip
  key tested first, every `rm` path guarded with `${VAR:?}`, compile scripts
  that never download, sorted and complete unset lists, one active revision
  key per repository, every clone folder (and the folder an interrupted
  clone leaves) in `.gitignore`, exact `==` versions in the pip lists, and
  the core pip list pinning the same versions as `cocoapy311.yml`.
- **Drift between the copies**: every copy of a repeated helper (cdfolder,
  error, gitclone, ...) and of the revision block is compared with the
  others, and each setup/compile pair must name the same folder. Bash
  prints each function in one standard layout (`declare -f`), so two
  copies compare equal whenever they are the same code. A helper with a
  deliberate second form lists it, with its reason, in `KNOWN_FORMS` of
  `test_drift.py`.
- **What a script does**, run in a temporary folder with no network: a
  skipped script leaves the shell unchanged, every copy of the Git download
  helpers retries and cleans up, pinned checkouts are reused on a rerun, and
  BCemu's setup refuses to finish with a missing model file.

No test installs a package, uses the network or writes outside a temporary
folder.

# Running the tests <a name="running"></a>

The tests need bash, git, Python and pytest; Cocoa does not need to be
installed.

**Step :one:**: Activate the Cocoa Conda environment and go to the `Cocoa`
folder.

```bash
conda activate cocoapy311
```

**Step :two:**: Run all tests. `-p no:cacheprovider` keeps pytest from
writing its cache folder into the repository.

```bash
python -m pytest -p no:cacheprovider installation_scripts/test
```

The run takes about 40 seconds; the BCemu file takes most of it. To run one
file, name it instead of the folder.

# The test files <a name="files"></a>

| File | What it checks |
| --- | --- |
| [test_static_checks.py](test_static_checks.py) | The rules every script follows, read from the text. |
| [test_drift.py](test_drift.py) | The copies of each repeated helper and of the revision block agree, setup and compile scripts fall back to the same folder, and every function a script defines is removed again. |
| [test_skip_keys.py](test_skip_keys.py) | Each package script, sourced with its skip key, returns 99 and leaves no variable, function or folder change behind. |
| [test_setup_git_retries.py](test_setup_git_retries.py) | Every setup script's own copy of the clone and fetch helpers, against a git that fails on purpose, and every copy of the block that turns a commit, branch or tag key into a checkout. |
| [test_setup_pinned_checkout.py](test_setup_pinned_checkout.py) | `setup_pyspk.sh` and `setup_fbre.sh` against a local repository: a rerun does not fetch, a missing commit is fetched, a folder that is not a checkout fails. |
| [test_setup_bcemu.py](test_setup_bcemu.py) | `setup_bcemu.sh` with a fake package whose downloader can miss a file: the setup fails on a missing model, repairs a transient miss, and `--models-only` restores one file. |

# Appendices <a name="appendix"></a>

### FAQ: A check fails on a script I did not change. Why? <a name="faq-shared"></a>

The checks read every script, so a failure points at the script that
breaks a rule, not at the script you edited. The message names the file,
the line and the change that fixes it. A failure in
`test_drift.py` or `test_setup_git_retries.py` usually means one script's
copy of a helper differs from the others; the message lists which files
hold which form and the lines that differ.

### FAQ: What do I add when I add a package? <a name="faq-new-package"></a>

Nothing in this folder. A new `setup_<name>.sh` and `compile_<name>.sh`
are picked up automatically. If a check fails on the new scripts, the
message says which rule of the skeleton (`setup_pyspk.sh` is the model) is
missing.
