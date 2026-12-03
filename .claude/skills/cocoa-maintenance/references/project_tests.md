RULE — read before a refreeze, before changing a frozen example, its
generator or the setting-sequence tests, and before reading or acting on
`tests/data_vector/test_accuracy.py`.

# Project tests: the frozen state and the accuracy tests

## 1. The frozen-test machinery of the cosmolike projects (and how to refreeze)

Every cosmolike project carries the same test technology under
`projects/<name>/tests/`, and a maintenance task that touches data
vectors, likelihood defaults, or reference values must work through
it, never around it. The pieces:

- `cocoa_test_utils.py` - the harness: the `EXAMPLES` table (one
  entry per frozen configuration, naming the likelihood and the
  provenance yaml), `load_frozen_info`/`build_point` (rebuild the
  exact frozen model and evaluation point), `single_model_chi2`, and
  the manifest/reference readers every test calls first.
- `generate_frozen_reference.py` - the ONLY writer of the frozen
  state. It refuses to run without `--overwrite`.
- `frozen/` - the state itself: `frozen_config_*.py` (the cobaya
  configuration fully resolved at freeze time, every option and
  parameter written out, plus the exact evaluation point), `data/`
  (the tests' own copy of data vectors, covariance, n(z), masks),
  the example-yaml snapshots (for humans to diff, never loaded),
  `reference_chi2.json`, and the TATT-generated vector.
- `manifest_sha256.json` - the SHA-256 pin of every file under
  `frozen/`; each test verifies it before evaluating anything, so
  nothing under `frozen/` is ever edited by hand.
- `tests/data_vector/test_cache_consistency.py::TestSettingSequences`
  in LSST Y1 binds the shared setting-sequence checks. Each sequence
  changes cosmolike settings in one process,
  as a notebook does between evaluations, and must match a fresh
  process at the final settings bit for bit, or stop with the named
  error. A change to a frozen example's bin counts or probe layout
  updates this file's sequence arguments in the same piece of work.

Two data designs coexist, and knowing which project has which is the
first step of any refreeze:

- Real-data projects (des_y3, desy1xplanck): the shipped `data_file`
  is survey measurements and can never be regenerated. Their freeze
  GENERATES fiducial model vectors into `frozen/data/` and computes
  the references against those, so references sit at chi2 ~ 1e-13
  (the SKILL.md Section 5.1 doctrine: checks live at their minimum).
- Simulated projects (lsst_y1, roman_real, roman_fourier, roman_kl):
  `data/` ships `.modelvector` files that ARE pipeline predictions
  at the fiducial. NLA references measure current-code-vs-shipped
  vector (exactly zero right after the vector is regenerated, small
  drift otherwise); TATT references always evaluate against the
  freeze-generated TATT vector regardless.

How a frozen model treats a likelihood key added after the freeze is
written in SKILL.md Section 5.2.

The refreeze procedure (maintainer-authorized, per project, from the
`Cocoa/` folder with the environment active - the frozen
configurations carry ROOTDIR-relative paths such as
`./external_modules/code/CAMB`, and running from anywhere else fails
there):

1. If a shipped simulated vector must change, regenerate it FIRST:
   build the model from the frozen configuration, keep the original
   `data_file` (the printed theory vector does not depend on the
   loaded data), set `print_datavector`/`print_datavector_file` at
   the shipped `data/<name>.modelvector`, evaluate once at the
   frozen point, and check the entry count against the old file.
2. `python ./projects/<name>/tests/generate_frozen_reference.py
   --overwrite` - deletes `frozen/`, copies the current `data/`,
   writes the resolved configurations, regenerates the TATT vector
   and its per-mask dataset descriptors (the `--mask` sweep
   variants; `TATT_MASK_VARIANTS` in the generator), computes every
   reference chi2, and pins the manifest.
3. The same script with `--baryons` - the per-method baryon drift
   vectors are NOT rebuilt by `--overwrite`, and the drift tests
   fail on missing files until this step runs. (`--tatt-masks`
   exists as the analogous incremental mode for the per-mask
   descriptors alone: pure text, no evaluations.) `--baryons` is
   ALSO required, without any `--overwrite`, after every core commit
   that changes the shear prediction: test_accuracy_baryons
   regenerates its vectors in place over the frozen drift files, so
   a shear-model change makes that rewrite differ from the manifest
   and every later test class errors at verify_frozen until the
   re-pin.
4. The full pytest suite.
5. Reconcile the printed chi2 values old-vs-new BEFORE committing: a
   refreeze absorbs EVERYTHING that changed since the last one, so
   every delta must be accounted for by a known, deliberate change
   (measure the absorbed drift first by running the reference tests
   against the old frozen state).

## 2. Interpreting the project accuracy tests

Every Cosmolike project carries `tests/data_vector/test_accuracy.py`.
The A1-A6 scans report measured differences as advisory results. The
native-integration selection check asserts that the adopted settings
meet the prediction-distance target at every tested point. Identify
which check ran before describing its result as a pass.

### 2.1 What the output is

The file runs two kinds of checks on frozen configurations:

- `KNOB` lines — a one-knob-at-a-time scan on the 3x2pt NLA
  configuration: each accuracy knob is raised alone and the resulting
  chi2 is compared with the frozen default-settings reference.
- A1-A6 — all knobs raised at once, one check per probe (cosmic
  shear, 2x2pt, 3x2pt) and IA model (NLA, TATT). The all-knobs set
  compares the default cosmolike accuracyboost 1 against 3, the
  highest value that stays healthy in every project scanned; the
  KNOB scan keeps 5 as a deliberate stress entry.

For a synthetic reference generated at the frozen parameter point,
that point is the chi2 minimum. The chi2 responds quadratically to a
settings change there, so the reported deltas measure the prediction
distance.

Before launching a numerical comparison or recommending defaults,
verify the metric, threshold, and probe and point coverage against the
user's instructions. Check that the code, saved test inputs, and README agree.
The prediction target is $\Delta\chi^2=\delta d^\mathsf{T}C^{-1}\delta d<0.2$
over all retained rows with the full masked covariance. It compares
predictions at the same physical point, not fits to the measured data.
Use 0.01, 0.05, or another
stricter prediction target only when the user requests it. Keep FoM
percent tolerances, emulator bins, and relative integration tolerances
independent of this criterion.

For total numerical error, compare vectors that change CAMB and native
settings together. Their covariance-weighted cross term prevents adding
the separate $\Delta\chi^2$ values. Choose the cheapest tested settings
that meet the requested criterion.

### 2.2 Investigation order when knobs move the chi2

Settle the cheap knobs before blaming the expensive one:

1. cosmolike `accuracyboost` first (cheap at run time);
2. camb `k_per_logint` second;
3. camb `AccuracyBoost` last. It is expensive, and an apparent CAMB
   sensitivity can masquerade as unresolved cheap-knob resolution: in
   roman_kl an apparent +0.80 from camb `AccuracyBoost` collapsed to
   +0.002 once `k_per_logint` reached 50.

`kmax_boltzmann` (cosmolike) and camb `kmax` are one physical cutoff
seen from two sides; move them together, never one alone.

### 2.3 Reading a knob's convergence scan

To decide what a delta means, scan the knob: evaluate the chi2 at
increasing knob values, always against the vector generated at the
default settings. Three shapes occur:

- Monotone rise to a plateau — the plateau is the real numerical
  error of the default. The roman_kl camb `k_per_logint` scan
  plateaus at 0.255 by 25; raising the default removes exactly that
  error.
- Explosion far beyond every other knob — an interface breakdown,
  not a refinement. The desy1xplanck `accuracyboost` scan is fine
  through 3.25, then +0.26 at 4 and +27 at 5. Cap the knob and file
  an interface bug.
- Oscillation with no plateau — a re-phasing interpolation grid, not
  a convergence property. The roman_kl `accuracyboost` scan jumped by
  0.3 to 3 between boosts 1.25 and 6 because the z-node count of the
  power-spectrum tables grew additively, re-phasing the linear-
  interpolation sawtooth at every boost. Do not chase such a shape by
  raising defaults; fix the grid. The cure, in every project's
  likelihood prototype: the boost refines the z grid dyadically
  (nested nodes, boost-1 grid unchanged, CAMB's 256-redshift cap
  respected by a fixed request grid), after which the same scan is
  monotone below 0.007.

### 2.4 What a measurement changes

- Fix cheap knobs in the example yamls, with a comment stating the
  measured numbers (the scanned values, the plateau, the resulting
  delta).
- Never bake a camb `AccuracyBoost` increase into a yaml without
  re-measuring at the raised cheap knobs; the roman_kl case in
  Section 2.2 of this file shows the expensive knob absorbing blame that belonged
  to a cheap one.
- Document caps in the likelihood yamls, next to the knob they limit,
  so a user raising the knob past the cap finds the warning where
  they type.
