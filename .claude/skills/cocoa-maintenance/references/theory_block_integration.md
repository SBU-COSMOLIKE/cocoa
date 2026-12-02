RULE — read before adding a theory block to Cocoa, or an external emulator
or model code that a theory block imports, and before reviewing one.

# Integrating an external code as a Cobaya theory block (the bfmt case)

This is the complete checklist for adding a new theory block, in the order
the pieces were built for `bfmt` (the baryonic feedback block). A theory
block has two kinds of ingredients: the theory-block repository (a Python
`Theory` class for Cobaya) and zero or more external emulator/model codes it
imports. For each numbered item, the bfmt example is named so you can open
the real files and copy their shape.

**Step 1 — keys in `set_installation_options.sh`:**
- One `IGNORE_XXX_CODE` per repository (commented = installed by default).
  bfmt: `IGNORE_BFMT_CODE`, plus `IGNORE_PYSPK_CODE`, `IGNORE_BCEMU_CODE`,
  `IGNORE_FBRE_CODE`, `IGNORE_BACCOEMU_CODE` for its emulators.
- One URL/NAME/pin trio per repository (SKILL.md Section 2.6). Pin third-party codes
  by COMMIT; pin the team-owned theory repo by TAG.
  bfmt: `BFMT_THEORY_URL`, `BFMT_NAME="baryon_suppression"`, `BFMT_GIT_TAG`.

**Step 2 — flag bookkeeping:**
- `flags_impl_unset_keys.sh`: `unset -v` for every new key
  (URL, NAME, GIT_COMMIT, GIT_TAG, GIT_BRANCH, IGNORE, OVERWRITE).
- `flags_derived.sh`: add `OVERWRITE_EXISTING_XXX_CODE=1` inside the
  `OVERWRITE_EXISTING_ALL_PACKAGES` cascade.

**Step 3 — setup scripts (one per repository, SKILL.md Section 2.2 skeleton):**
- Theory repo: clone at the pin into `external_modules/code/${XXX_NAME}`.
  bfmt: `setup_bfmt.sh`.
- Each emulator code: clone at the pin. If the code needs a source patch
  (for example removing an unwanted import that hijacks another module),
  apply it in setup with an idempotent `sed`, placed AFTER the clone block
  so re-runs also patch existing clones.
  bfmt: `setup_bcemu.sh` comments out BCemu's `from .spectra import ...`
  (it imported camb at package load, shadowing Cobaya's path-checked CAMB).
- The internet invariant decides where pip install goes (SKILL.md Section 2.7):
  if the package downloads model files, BOTH the pip install and a download
  trigger go in setup (bfmt: `setup_bcemu.sh`, `setup_baccoemu.sh`);
  if it is fully offline-installable, pip goes in a `compile_XXX.sh`
  (bfmt: `compile_pyspk.sh`, `compile_fbre.sh`).

**Step 4 — wire the runner lists:**
- Add each `setup_XXX.sh` to the matching array in `setup_cocoa.sh` and each
  `compile_XXX.sh` to `compile_cocoa.sh`. A repository whose setup does
  everything has NO compile script and no compile entry.

**Step 5 — Python runtime dependencies:**
- Because compile-time pip uses `--no-dependencies`, every runtime import of
  the new codes must be seeded in `PIPCP`
  (`setup_pip_core_packages.sh`) with a pinned version, after the dry-run
  check of SKILL.md Section 2.8. Find the imports with:

      grep -rhE "^(import|from) [a-zA-Z0-9_]+" <pkg>/*.py | sort -u

  bfmt additions: `pydantic` (pyspk), `smt==1.0.0` + `wget` + `msgpack`
  (BCemu), `swiftemulator` (FBRE), `progressbar2` (baccoemu).

**Step 6 — the symlink into Cobaya (start/stop pair):**
Cobaya finds a theory class at `cobaya/cobaya/theories/<blockname>/`.
Cocoa does not copy files there; `start_cocoa.sh` creates a symlink and
`stop_cocoa.sh` removes it. Add one block to EACH file, guarded by the
block's OWN IGNORE key (never copy the guard key from the neighboring
block; SKILL.md Section 5 lists that trap):

```bash
# in start_cocoa.sh
if [[ -z "${IGNORE_BFMT_CODE}" ]]; then
  ECODEF="${ROOTDIR:?}/external_modules/code"
  COBTH="${ROOTDIR:?}/cobaya/cobaya/theories"
  TMP="${BFMT_NAME:-"baryon_suppression"}"
  TMP2="bfmt"   # the name Cobaya sees: theory block `bfmt`
  if [[ ! -L "${COBTH:?}/${TMP2}" ]]; then
    ln -s "${ECODEF:?}/${TMP}" "${COBTH:?}/${TMP2}" \
      >>${OUT1:?} 2>>${OUT2:?} || { error_start_cocoa "${EC34:?}"; return 1; }
  fi
  unset -v ECODEF COBTH TMP TMP2
fi

# in stop_cocoa.sh
if [[ -z "${IGNORE_BFMT_CODE}" ]]; then
  COBTH="${ROOTDIR:?}/cobaya/cobaya/theories"
  TMP="bfmt"
  if [[ -L "${COBTH:?}/${TMP}" ]]; then
    rm -f "${COBTH:?}/${TMP:?}"
  fi
  unset -v COBTH TMP
fi
```

The repository must contain `<blockname>.py` defining
`class <blockname>(Theory)` at its top level for the symlinked folder to
work as a Cobaya theory package.

**Step 7 — housekeeping:**
- Add every clone destination (`external_modules/code/<name>`) to
  `Cocoa/.gitignore` and verify with `git check-ignore` (SKILL.md Section 2.12 —
  otherwise `git add --all` stages the clone as an accidental submodule).
- Document the block: keys quote + usage in the theory repository's README,
  and a short section in the consuming project READMEs pointing to it.

**Step 8 — theory-block code expectations (lives in the theory repo, not
here, but reviewers should check):**
- Sample rejection returns `False` from `calculate()` after logging a
  warning. NEVER `raise LoggedError` for a per-sample rejection: LoggedError
  is in Cobaya's `always_stop_exceptions` and kills the whole run.
- Validate sampled parameters and emulator training boxes; out-of-range
  redshifts degrade to S=1 or a clamped boundary value, never silent
  extrapolation.
- Load emulator files ONCE in `initialize()`; per-sample updates go through
  the emulator's public per-call API.
- Compute on a small internal grid and 2D-spline onto the grid the
  likelihood requests (the Cobaya matter-power-interpolator strategy), so
  cost does not scale with the likelihood's interpolation grid.

**Verification for the whole integration:** `bash -n` every touched script;
`source setup_XXX.sh` end-to-end in the cocoa environment; run a cobaya
evaluate with the block enabled and once with it disabled, and compare.
