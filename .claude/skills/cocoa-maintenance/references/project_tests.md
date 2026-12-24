RULE — read before a refreeze, before changing a frozen example, its
generator or the setting-sequence tests, and before reading or acting on
`tests/data_vector/test_accuracy.py`.

# Project tests: the frozen state and the accuracy tests

Use LSST Y1's `tests/` layout and data-vector guide section order as the
reference for subsequent projects. Explain any project-specific difference.
Accuracy tests of emulator outputs not consumed by CosmoLike, including CMB
TT/TE/EE, belong in the emulator repository's `test/` directory with their
own configurations and README. Project tests retain sampler-configuration
checks and link to that central comparison.

Write the guide for a student running the tests, not for another developer.
For each check, give a standalone command, or the shared Running section that
holds it (SKILL.md Section 3.0b), explain its terminal output and
state what a pass establishes. For each figure, give the command to recompute
it into `chains/` and, when saved inputs exist, to redraw it there without models. Each "Running" section
writes its commands out, thread exports included. Accuracy failures need a
fixed-point diagnostic against a common refined reference, with individual
controls and measured costs; never promote a slower default automatically.
Explain how a new physical model supplies its own configuration, points and
reference. A previous model's accuracy result does not validate it.
Call the default inference settings the "MCMC baseline", not "ordinary".
Use physical descriptions instead of internal check labels in explanations.
For the MCMC accuracy-cost diagnostic, measure with five OpenMP threads (or
every core of a machine with fewer; `TIMING_OMP_THREADS` in
`shared_test_units/common.py`) and one BLAS thread. Plot percentage
runtime changes relative to the reference, with the thread counts
visible; retain raw seconds in the saved records.
Put components normalized to different reference times in separate panels,
and name each denominator on its axis. Those percentages are not durations.
Label the timed components "CAMB + CosmoLike" and "CosmoLike". Explain that
each configuration is timed by one call at one point fixed in the script,
after an untimed warm-up.
Before adopting a guide across projects, have separate didactics and brevity
reviewers agree on the necessary instructions and remove repeated explanation.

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
- `check_frozen_inputs.py` and `data_vector/plot_nmodels_accuracy.py`
  (where a project has them: replay, baseline-yaml check, N-models
  redraw) write only below `chains/` (golden rule 18).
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
4. The same script with `--nmodels` (the reference predictions of the
   N-random-models check at its saved points) and `--nmodels-focused
   EXAMPLE` (the 25 focused inputs; example2 in lsst_y1), only when
   their settings or input coordinates change; neither draws new
   points. A refreeze leaves `tests/fisher_reference/` alone. The
   docstring of `generate_frozen_reference.py` lists `--refreeze
   EXAMPLE` and the other modes.
5. The full pytest suite.
6. Reconcile the printed chi2 values old-vs-new BEFORE committing: a
   refreeze absorbs EVERYTHING that changed since the last one, so
   every delta must be accounted for by a known, deliberate change
   (measure the absorbed drift first by running the reference tests
   against the old frozen state).

## 2. Interpreting the project accuracy tests

The A1–A6 scans in project accuracy suites report advisory measurements.
Use the native comparisons below to choose ordinary chain settings.
Identify the probe, parameter sample and reference when reporting a pass.

Carry the accepted integration settings into the fiducial accuracy checks,
then use the accepted complete baseline for the parameter-space comparison.
Synchronize the ordinary YAMLs and saved test inputs when that baseline
changes. Higher-accuracy reference settings are not automatically new defaults.

The combined numerical-accuracy comparison retains its 50 saved test points
and adds 25 focused points with all sampled cosmological and nuisance
parameters varied together. Use the matching saved Fisher distribution and
record the joint region, priors and seed used to draw them. Keep fixed model
parameters fixed; condition a saved Fisher precision when necessary. Do not
rebuild the Fisher solely for this comparison. Require prediction
Δχ² < 0.2 for the focused points, report prior-tail failures separately, and
show all 75 points with distinct group markers. Reuse saved predictions only
when the points, physical model, numerical controls and covariance match.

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

When the synthetic data equal the baseline mean at the frozen parameter
point, the baseline residual vanishes. At that point the change in the
Gaussian fit statistic equals the prediction distance. For observed data,
or a different physical point, evaluate the distance directly from the two
mean vectors.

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
the separate $\Delta\chi^2$ values. Select by golden rule 1 on the focused
sample.

**Which points determine ordinary settings?** Save two sets per configuration:
25 focused draws from a representative posterior, or from the Fisher
approximation, and 25 broad draws from the allowed analysis prior, all inside
the emulator-friendly region (SKILL.md, section "The emulator-friendly region
for tests"). Vary cosmology and nuisance parameters together in both sets.
Preserve parameter correlations and active priors. Record the seed,
point source, coordinates and fixed model choices. Reuse the same points when
comparing candidates. Keep known failures as additional regression points.
Prefer these samples to a check's own: points far from the fiducial
usually belong to the N-models check.
Count reused draws explicitly: evaluating 25 points for each of four
probe/model combinations gives 100 evaluations. A fixed-nuisance comparison
isolates the dependence on cosmology and leaves joint coverage untested.

Require $\Delta\chi^2<0.2$ against a stable refined prediction at every
focused point for ordinary MCMC, evaluate, Nautilus, minimization and profiles.
Use the full covariance of the retained bins for that configuration. Report
broad-prior errors separately, including the affected parameters, the chosen
postprocessing setting, its cost and remaining error. If those regions carry
posterior weight, include representative draws there in the focused check.
Broad-prior failures, however many, do not by themselves justify raising
the ordinary defaults. The test reports and plots them with the count of
failing points, and the user decides whether to request more precision or to
correct the broad points in postprocessing.

**Which setting should ship?** The script selects by golden rule 1: ordinary
controls first, probe-specific controls before global boosts, the first
passing candidate as base, then the gain test and the 10% rule on committed
times. Tests report the recommendation; a reviewed configuration change
adopts it.

Use the same ordinary native and CAMB controls as the full Fisher baseline,
with the ordinary multipole cap and all active non-Limber early exits
disabled (golden rule 2). A change to the ordinary settings calls for
a fresh short global High/Higher/Highest ladder from those controls.
Evaluate the approximate FoMs with selected refined
columns only. Reserve the search over local controls and costs for ordinary
inference. Keep existing contour calibrations as separate inputs.

### 2.2 Investigation order when knobs move the chi2

Settle the cheap knobs before blaming the expensive one:

1. test the relevant local probe control first, then a global CosmoLike
   `accuracyboost` if the error remains;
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

- Change ordinary YAML settings when the focused comparison warrants it,
  and document the tested controls and resulting prediction distance.
  Broad-prior misses alone belong in the advisory results with measured
  postprocessing settings.
- Never bake a camb `AccuracyBoost` increase into a yaml without
  re-measuring at the raised cheap knobs; the roman_kl case in
  Section 2.2 of this file shows the expensive knob absorbing blame that belonged
  to a cheap one.
- Document caps in the likelihood yamls, next to the knob they limit,
  so a user raising the knob past the cap finds the warning where
  they type.
