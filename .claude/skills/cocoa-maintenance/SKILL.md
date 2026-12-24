---
name: cocoa-maintenance
description: >
  Rules for editing Cocoa's README files and bash installation scripts
  (set_installation_options.sh, installation_scripts/*.sh, setup_cocoa.sh,
  compile_cocoa.sh, start/stop scripts). Use this skill whenever the task
  touches Cocoa's README.md, a project README, any *.sh file, the conda yml
  files, release tags, or environmental keys, or any Python file committed
  to a Cocoa repository (tests, generators, drivers, sampler example scripts,
  notebook wrappers, plotting scripts): Section 8 is the Python style
  contract. This repository does NOT contain the Cosmolike C code; this
  skill covers Cocoa's shell layer, its documentation and its Python.
---

# Cocoa maintenance: README, bash scripts and Python scripts

## Golden rules (check every change against these)

1. Runtime is critical for MCMC, evaluate, Nautilus, minimization and profiles.
   Per configuration, save 25 focused and 25 broad-prior draws with **cosmology
   and nuisance parameters varied together**. Use a fixed seed and reuse the
   exact rows across candidates. Take the focused sample from posterior draws
   or a Fisher approximation. Keep every point, focused or broad, inside the
   emulator-friendly region (cocoa-maintenance skill, section "The
   emulator-friendly region for tests"). Preserve known failures separately.
   Prefer these samples (and the N-models and E5 points that section
   lists) to a sample of a check's own: points far from the fiducial
   usually belong to the N-models check.
   The focused sample sets the minimum acceptable MCMC accuracy. At each
   focused point require $\Delta\chi^2=\delta d^\mathsf{T}C^{-1}\delta d
   <0.2$ against a stable refined prediction with the same parameters, mask
   and full retained-bin covariance. Report broad-prior errors at the MCMC
   setting and at the postprocessing setting. The script takes it from the
   candidates at least as strict as the MCMC setting of each configuration it
   tests (a tolerance no larger, every other control no lower), in a fixed
   order of expected cost: the first with Δχ² below 0.2 at every broad point
   or, if none passes, the one whose largest per-configuration median Δχ² is
   smallest, with a warning that lists the points not below 0.2.
   Broad-prior failures, however many, do not by themselves require a slower
   MCMC default: the test reports and plots them with the number of failing
   points, and the user decides whether to request more precision or to
   correct the broad points in postprocessing.
   The accuracy figure shows the broad draws and the focused points
   together, as lsst_y1's accuracy_nmodels75 figure does: Δχ² against Ωm
   with the 0.2 line, and the (Ωm, A_s) plane with the Fisher contours.
   The focused sample uses the model of the example the test runs (ΛCDM
   when that example fixes w and wa, as lsst_y1's example 2 does), and the
   contours are that model's Fisher contours, centered on the fiducial.
   Fixed-nuisance tests isolate mechanisms.
   Selection: the script tests candidates in a fixed order written in it
   (expected cost; local probe controls before global boosts). The base is the
   first candidate in that order that passes at every focused point (the
   starting set only if it passes); if none passes, the script fails and lists
   the failing points. Higher accuracy wins when it costs little: the script
   selects the last candidate in the order that passes, is stricter than the
   base (every control at least the base's, one higher), has a median gain of
   at least 0.1 (the base's median Δχ² minus the candidate's, over the focused
   or over the broad points), and adds, in CosmoLike time and in CAMB time
   each, under 10% of the base or under 0.01 s per evaluation. The added time
   is measured against the base, never chained. All selections whose controls
   one example carries share one such budget, in CosmoLike time and in CAMB
   time each, measured in committed times from the combination of their bases
   (settings combine at each control's most accurate value); for a w0wa
   example these are its w0wa selections, and the budget starts from the ΛCDM
   bases. Over budget, the selections that add time where it is over return to
   their bases in order of the smallest median gain (focused or broad,
   whichever is larger) until the setting fits; the re-timing step times each
   combination in that order. Bases never return; the guide reports any cost
   over budget. The final combined setting goes in the yamls by rule 11 and
   must pass at every focused point, or the script fails. For a w0wa example,
   the ΛCDM setting is tried first on the w0wa focused sample and kept if it
   passes; otherwise the base is the first passing candidate at least as
   strict as the ΛCDM setting. The guide reports how much slower ΛCDM would
   run with the w0wa setting.
   CosmoLike and CAMB are timed separately (one warm-up, ten changing
   points, same workload, actual OpenMP threads, one BLAS thread; EMUL2
   examples have no CAMB time), committed in the
   script's record for every candidate with a hash of its settings; a
   missing or mismatched entry fails the run. Re-timing is a separate
   explicit step, outside the guide's reproduction order. Timings taken
   during a run are reported and never select. Keep configuration changes
   explicit; the test must not rewrite YAMLs. Check bitwise equality when
   expected and determinism across calls and threads.
2. Fisher convergence starts at the actual ordinary MCMC settings (native
   and CAMB), with the ordinary non-Limber cap. For every five-point
   derivative, including the baseline, disable all active real-space
   non-Limber early exits. Set the gg and gs tolerances to zero, and
   also the ss tolerance when `adopt_limber_ss: 0`.
   Build the full baseline once. Use a short global High/Higher/Highest
   ladder with the approximate FoM formula and selected refined columns only.
   The local-multiplier runtime search is for ordinary inference. When ordinary
   settings change, rerun the cheap screen from the new baseline. Keep an existing E5 contour
   calibration separate. The LSST Y1 and Roman real non-Limber cap is 225.
3. Use the converged Fisher settings for derivatives. For E5 and every
   emulator-versus-CAMB comparison, both predictions use the ordinary MCMC
   settings. Keep the E5 benchmarks in `tests/fisher_reference` at that
   accuracy. The postprocessing setting is the one the rule 1 script
   chooses.
4. EMUL2 (`use_emulator: 2`) — the hybrid emulator — means CAMB is out of the
   game: no EMUL2 run, example, chain or sampler configuration involves CAMB
   (no CAMB background, distances, σ8 or growth; no emulator option that
   pulls from CAMB). Emulator-accuracy verdicts (E5 included) evaluate the
   full EMUL2 route against a separate CAMB-only evaluation. Tests may build
   a mixed candidate (CAMB background + an emulated matter power) only as a
   diagnostic that separates the matter-power emulator's error from the
   other emulators' errors — never as the accuracy verdict and never in a
   run. Emulator support is enforced by prior-block cuts and the
   background_caps likelihood. All projects intersect their own analysis
   priors with 0.89 ≤ n_s ≤ 1.04 and Ω_m < 0.475. Preserve tighter priors.
   For a derived Ω_m, enforce the cut on the provider value. Record the
   bounds of the actual draws with saved comparisons and forecasts.
   Both routes use Cocoa's default nonlinear model, HMCode2020
   (`halofit_version: mead2020`), the hybrid emulator's model and the
   more precise one; Takahashi is not used for new work and remains only
   as provenance (earlier shipped covariances, data-vector emulators
   trained on it, external code-comparison inputs).
5. Shared physical quantities (growth factor D(z), σ8 and S8, P_cb, distances,
   Ω_X(z)) come from the shared implementation (the cosmolike core, the emulator
   theory blocks), never from a private re-derivation in a project. A project
   review compares their values numerically with lsst_y1 at one shared point and
   states what it did not compare.
6. Projects stay consistent. lsst_y1 is the reference for layout, physics choices
   and defaults; any difference carries its project-specific reason next to it.
   Test READMEs reuse its wording as well as its section order: copy shared
   mechanisms, instructions, output explanations, table headers and timing
   conventions verbatim wherever they apply. Change only project paths,
   measured values, settings and genuine differences in physics or available
   checks. Do not paraphrase a shared explanation for variety. In particular,
   keep the EE2, frozen-emulator and scale-cut sections parallel. Check the
   actual test selectors and saved outputs before adapting an example; never
   imply that an unavailable check or unmeasured result exists.
   Corresponding plots reuse the same layout, axis labels, markers, color
   scale and Fisher-contour conventions. Comparison titles name both
   calculations and their differing settings from the saved records. Have
   an independent agent check cross-project wording and plot consistency;
   preserve documented differences in physics and measured results.
   Before declaring a project consistent, compare every corresponding section
   in both `tests/README.md` and `tests/data_vector/README.md` against LSST Y1,
   including figure explanations and reproduction commands. Normalize project
   names, paths, measured quantities, and figure and table numbers for the
   comparison; inspect every remaining wording difference. Keep only
   differences required by actual physics, available tests or plotted
   groups, and record those exceptions in the review receipt. Checking
   section order or a few selected sections is insufficient. The
   independent reviewer must check this complete comparison.
7. Fable writes every README, doc, docstring, comment block and notebook
   markdown cell. Code agents change code and keep only minimal comments next to
   it. Every code change gets a review pass, repeated until clean.
8. Tests: no monkey patches; every test must be able to fail.
9. No untraceable numbers: every number in a README, note or skill is printed by
   code in the repository or held in a committed record. Where a project has
   `tests/data_vector/update_readme_results.py`, write the result tables of
   its `tests/data_vector/README.md` with that script's `--install`
   (rule 18); `shared_test_units/MAINTAINERS.md` of Cosmolike Core names
   each table still copied from a record by hand. Keep the values a run measures or selects out of the prose. Fable
   writes the prose (rule 7); the script writes only the table rows. Before
   committing regenerated tables, have a fresh agent check their numbers
   against the records, the formatter code and the notation of Section 3.1.
10. READMEs and skills describe the current state: no history, "superseded"
    notes or people's names. Avoid dates where possible: keep a date only when it
    is part of a name the reader needs (a data release, a publication, a file or
    folder the code reads); a measurement stays without the date it was taken.
11. Pin every setting explicitly, today's default included: defaults drift and
    break every example built on them. Each likelihood class yaml
    (`likelihood/*.yaml`) declares every CosmoLike option its code reads, with a
    comment a student can follow; every CAMB block states every CAMB extra_arg
    the run depends on (the theory has no class file); likelihoods call every
    setter explicitly; a review flags any setting left to a code default. CAMB's
    own default N_eff is 3.044 while Cocoa uses 3.046, so a block without an
    `nnu` line silently runs at 3.044. Example yamls stay short: their
    likelihood block lists only the options whose value differs from the class
    yaml, each with its comment, plus one line pointing to the class yaml for
    the rest. The class yaml carries the CosmoLike options of rule 1's w0wa
    selection for its own probe combination. A class yaml with no w0wa
    selection of its own takes that of the cheapest combination with a w0wa
    selection that contains it: the lowest committed rule 1 CosmoLike time
    at its selected setting, among combinations that compute every block of
    its data vector with the same samples and bins (3x2pt, not 6x2pt, for
    2x2pt). If none has one, the tests select w0wa for the largest
    combination; until then the class yaml keeps the cheapest containing
    ΛCDM selection, listed as missing in the tests guide. An example whose
    selection differs overrides the options that differ in its own yaml
    (for ΛCDM, an explicit optimization), with a comment naming the
    selecting test; every yaml of that example (EVALUATE and each sampler
    folder) carries the same override (a post/ yaml may raise it to rule
    1's postprocessing setting), and its tests, benchmarks and Fisher
    ladders read it, never the class default.
12. Never push. Commit only in the repository you mean
    (`git rev-parse --show-toplevel`).
13. Check every setting before an expensive run. Before starting anything
    longer than a few minutes (a job queue, a FoM ladder, a Fisher reference,
    E5, N-models, a refreeze), list every configuration the run reads —
    benchmark yamls, frozen configurations, fixtures, and every configuration
    the code derives at runtime (copies, merges, temporary yamls) — and check
    each against the current standard: `halofit_version: mead2020`, `nnu` and
    `standard_neutrino_neff` 3.046, each example's pinned CAMB set, MCMC
    accuracy for route comparisons, Fisher settings only for derivatives,
    and all active non-Limber early exits off in derivatives (rule 2).
    Check twice, once in the files (grep the keys in every configuration
    read) and once in the settings the
    run itself records (its `numerical_settings` output from a short first
    stage, or a dry run). A run whose configurations were not checked is not
    started, and results from a configuration that fails the check are not
    reported.
14. Tests are reproducible end to end by running the committed scripts:
    seeds, test samples, candidate orders and thresholds are fixed in them,
    and no step of a run waits for a decision by a person or an agent ("if
    it fails, investigate" is not a step; a script that scans and selects
    is). Timings never choose, except rule 1's committed times. The tests
    guide lists every script in reproduction order, with rule 1's re-timing
    step listed separately. Every proposal for a new test or study states
    how it meets this rule.
15. Skill edits are gated, typos included. Before changing any
    agent-instruction file (anything under .claude/skills/, a project
    AGENTS.md or .claude/CLAUDE.md), write the edit as removed and added
    lines in a brief with the maintainer's request in their own words. A
    fresh adversarial subagent (never a fork; model named as the delegation
    rules require) reads the whole of each file the edit touches and every
    copy or restatement of the rule, and tries to show that the edit
    misreads the request, contradicts or duplicates another rule, changes
    an earlier ruling, leaves a loophole, is unclear or is longer than the
    request needs, giving file, line and a replacement. The adversary
    reports the edit's net added lines per file. Added agent-instruction
    text beyond the request stays only if it prevents a likely mistake.
    Removing text is a change too: the adversary checks what the removed
    text was for (an exception, a pointer) before it goes.
    If the adversary raises any problem, fix or answer each and run another
    round with a fresh adversary. Never more than three rounds. Points
    still open after the third round, and any the adversary leaves to the
    maintainer, go to the maintainer, and the reply lists every problem
    with its fix or answer. The parent never settles them, and the files
    stay as they are at each disputed point until the maintainer rules.
    Apply the text to every copy of the rule. Only the parent applies these
    edits; workers, Fable included, return proposals. Show the maintainer
    the final diff, never a summary.
16. Changes that feed expensive runs are gated. Before any change
    (tests/, shared_test_units/, a yaml, a likelihood or core code) that a
    run longer than a few minutes (rule 13) will use, write the change and
    the run, with its rough cost, in a brief quoting its reason (the
    maintainer's words, or a finding that passed the triple check in
    "Reviews: writing and receiving"). Rule 15's rounds follow; each fresh
    adversary also checks every configuration the run reads. These rounds
    are the change's rule 7 review, and a code agent applies the change.
    The run never starts before the last round or while a finding is open.
17. Bash scripts (installation scripts, test drivers, sbatch files) use
    bash 3.2 syntax, which every system runs (no associative arrays,
    `mapfile`, `${v,,}`, or `"${a[@]}"` of an empty array under
    `set -u`). They call only bash, `sh`, bash builtins, `conda`, GNU sed,
    what the cocoa conda environment holds on every platform (coreutils,
    python, pip and the tools pip installs, `mpirun`, git, git-lfs, wget,
    curl, make, cmake, compilers, `xz`), and `find`, `tar`, `unzip`,
    `patch`, `awk` and `grep`, each with options all common versions
    share. Never add a command outside these, such as `flock`.
    Sbatch files may also call the cluster's `module` and `hostname`.
    Python and pip run only from the .local environment that
    start_cocoa.sh activates (`python`, `${PYTHON3}`, `${PIP3}`,
    `${ROOTDIR}/.local/bin/python`), never from conda (`conda run`,
    `$CONDA_PREFIX/bin/python*`, `${GLOBALPIP3}`), except
    `${GLOBALPYTHON3} -m venv` in setup_cocoa.sh, which creates .local.
    On an import error, fix the interpreter, never PYTHONPATH or the
    Cobaya install.
18. Project READMEs, and the shared test units README they send readers
    to, are written for an advanced undergraduate who runs the code, not
    for its maintainer. Every script of a project, the covariance build
    and the shared cosmolike_core scripts a project runs included, writes
    below the project's `chains/` folder by default; only an option or
    script whose job is to write into the repository (`--install`,
    `--write-yamls`, `publish_run.sh`, `generate_frozen_reference.py`)
    writes there (`tests/`, `data/`, a README, a yaml). A README gives the
    full path of `chains/` once, near the top, then starts output paths
    in prose at `chains/` (`chains/native_integration/`); commands keep
    the full path. It never explains those options or scripts, nor lists
    them in its file tables or rule 14's order: they stay for the
    maintainer's agent. **Whoever adds, changes or removes such an option
    or script updates its documentation in the `MAINTAINERS.md` of that
    part of Cocoa** (for the test tools, `shared_test_units/MAINTAINERS.md`
    of Cosmolike Core), which no README links. A reader copies a result
    from `chains/` into the repository.

Follow these rules exactly. When a rule below conflicts with your own idea of
"better code", the rule wins. Do not improvise improvements.

## Required first action for agents and after compaction

- Every worker, whether a Claude subagent (Anthropic) or a Sol subagent
  (OpenAI), must first read this skill and
  the applicable project instructions before starting its assigned work.
  A parent agent's summary of the rules does not replace reading them.
- Immediately after every context compaction, reread the applicable skills
  and project instructions before resuming work. The compacted summary is
  not a substitute, even if it says those instructions were read earlier.
- Delegation does not transfer final-review responsibility: the parent
  reviews the returned changes against the applicable instructions before
  reporting completion. Review means evidence, not the agent's report.
  Read the git diff of every file the agent touched and confirm that no
  other file changed. Rerun the agent's key check yourself (the test, the
  render check, the comparison script) when it takes minutes. For a run
  of hours, inspect its output files and record instead.
- Put a long brief in a file and give the worker its path; a pasted
  brief stays in the parent's context and can be cut off. Name the
  worker's model explicitly. A worker never spawns its own subagents.
- A reviewer gets the diff and the rules, not the parent's conclusion.
  Never write "do not flag X" or "at most minor" in a review brief:
  severity is the reviewer's call. Present a guide's current layout
  as open to critique, not settled: a brief for a test guide gives the
  reviewer the facts (what each check computes, on which points, in which
  cosmology, which settings it chooses) and asks for structural findings
  and missing motivation as well as wording.
- The worker ends with a status: done, done with concerns, or blocked.
  It lists every judgment call it made. On a scientific choice or an
  unclear rule it stops and asks; bad work costs more than no work.
- Before acting on a maintainer directive that changes a rule, deletes
  or moves a file, or starts a run of hours, restate it in one line
  ("Removing every CMB mention from the five READMEs, adding no
  pointer") and then act. A misreading shows before it lands.
- When the maintainer asks for Sol subworkers, use GPT-6 Sol exactly. Do not
  substitute GPT-6.1 Sol or GPT-6.2 Sol. Keep scientific decisions and final
  review with the parent agent.

## Reviews: writing and receiving

The red team and the implementers work as separate teams. These rules
apply to both sides, Claude and Sol agents alike. The settled maintainer
decisions are listed in `references/maintainer_decisions.md`; read it
before writing or answering a review.

Writing a review (read-only: the reviewer reports, the implementer fixes):
- Each finding gives its location (file:line or README section), what is
  wrong and why it matters. Comment only on what was read.
- Severity: High is a wrong number, physics or claim, or a test that
  cannot fail. Medium is misleading text, a missing check, or a
  difference between projects with no physical reason. Low is wording
  or figure polish.
- A finding that contradicts a maintainer decision is reported as
  "conflicts with decision X", not as a defect.
- End with what was not reviewed, one line each with the reason.
- A claim about what a test or figure uses cites the file the code
  loads, found by tracing the loader in the test code, never by file
  name; quote that file. A "project X does Y" comparison needs the same
  evidence for both projects, whoever states it.
- Triple check before release. Every High finding, and every finding
  whose fix triggers computation, passes three checks: the reviewer's
  quoted evidence; an adversarial subagent that sees only the claim and
  the code and records, and tries to prove the finding wrong; and the
  parent re-reading the quoted files. A finding that does not survive is
  dropped or rewritten. Changing a finding's severity or direction makes
  it a new finding, checked the same way. A finding that triggers
  computation states the runs and their rough cost.

Receiving a review:
- Verify each finding against the code and records before changing
  anything; a reviewer can lack context.
- If any finding is unclear, ask before fixing any of them.
- A finding that conflicts with an earlier maintainer decision goes to
  the maintainer; do not implement it.
- Every finding gets one outcome in the reply: fixed (where), declined
  (with evidence), needs computation (added to the run list), or needs
  a maintainer decision. None is dropped silently.
- No performative agreement, to a reviewer or to the maintainer: never
  "You're absolutely right", "Great point" or "Let me implement that
  now" before checking. Restate the requirement, ask, push back with
  evidence, or do the work and say what changed.

## 0. Absolute rules (read first)

1. **NEVER merge, deduplicate, or refactor the bash scripts.** Every
   `setup_XXX.sh` / `compile_XXX.sh` / `unxv_XXX.sh` intentionally repeats the
   same helper functions and structure. This repetition is a design decision:
   each script must be readable top-to-bottom on its own and must work mostly
   standalone. Do NOT create shared helper libraries, do NOT extract common
   functions into a sourced file, do NOT "simplify" `set_installation_options.sh`
   by looping over keys. If you think a merge would help: it does not. Skip it.
2. **Make minimal diffs.** Change only the lines the task requires. Never
   reformat, re-indent, or re-wrap lines you are not changing.
3. **Never `git push`** (golden rule 12). Work on a branch (usually
   `bugfix`), commit when asked, and let a human push and squash-merge.
4. **Never commit in the wrong repository** (golden rule 12):
   `Cocoa/projects/<name>/`, `Cocoa/external_modules/code/<name>/` and
   `Cocoa/cobaya/` may be separate git repositories.
5. **Verify before claiming.** After editing a script run `bash -n <file>`.
   After editing a README run the render check (Section 3.7). Report the
   actual output; if a check fails, say so. A regression test proves a
   fix only if it fails without the fix. Revert the fix, run the test and
   see it fail, then restore the fix and see it pass; report both runs.

## Required Cocoa likelihood pattern

The user explicitly requires the LSST Y1 implementation and coding style,
not a new interpretation of its architecture. Before editing a likelihood,
read `projects/lsst_y1/likelihood/_cosmolike_prototype_base.py` in the Cocoa
checkout and the corresponding probe subclass. Follow their class methods
and call order directly. Developers already know this pattern; changing it
makes the code harder to maintain even when the new code computes the same
quantity.

- Put native initialization calls directly in the base class `initialize`.
  Do not extract `init_two_point`, `check_two_point`, `two_point_spectra`,
  adapters, dispatchers or equivalent helper layers.
- Follow `get_requirements`, `set_cosmo_related`, `set_source_related`,
  `get_datavector`, `internal_get_datavector`, `compute_logp` and `logp`
  where those operations are needed. Do not add empty methods just to make
  the names match. The provider and native calls must actually follow the
  established sequence.
- Numerical controls and their validation belong in the C++ initialization
  functions, following `generic_interface.cpp`. The native interface owns
  the data, covariance and mask singleton and the joint chi-squared.
  Do not implement a parallel Python covariance/likelihood-state framework.
- Use explicit assignments and named native arguments. Do not introduce
  field-name registries such as `ARRAY_NAMES`, `SCALAR_NAMES` or optional
  field schemas to generate calls. Put each named argument on its own line.
- Keep necessary theory-input checks short and inside the likelihood class;
  do not create input/bispectrum container classes or validation modules.
- Production YAMLs and notebooks use CosmoLike's IA normalization and pivot
  directly: `c1rho = 0.01389` and `zpivot = 0.62`. A conversion from an
  upstream convention belongs only to the explicit code-comparison notebook.

## Do not overengineer

Do not add abstractions, wrappers or protective layers when straightforward
code already serves the purpose. Follow the existing implementation in
CosmoLike and the other Cocoa projects, including their ordinary Python
calling and array conventions. Repeating clear code is preferable to a new
framework, and moving an unwanted abstraction to another file is not
consistency: a generic framework, attribute-sealing mechanism or notebook
protection system is not an improvement merely because it can be written.
Keep ordinary copies of caller-supplied arrays where needed, and the existing
numerical validation and cache-invalidation checks; do not surround them with
a second Python framework. Before adding a helper, identify the concrete
calculation it serves and inspect the corresponding existing implementation.
Documentation explains that calculation, not a new programming model invented
for one project.

## Required Cocoa project layout (compare with lsst_y1, file by file)

`projects/lsst_y1` is the reference layout for every project. Treat this
section as a checklist, not as advice. Before creating a file, a folder or
a Python module in a project, open the matching
place in lsst_y1 and do what it does. A review of a project compares the
layout with lsst_y1 file type by file type, not only the prose, and says what
it did not compare. It also runs the physics-consistency step below: a layout
and prose review alone does not catch a project that computes the same
physics a different way.

- **One route for computing.** Predictions come only from Cobaya theory
  blocks, the compiled interface (cosmolike_core, including
  `cosmolike/3pcf/`), the project's `likelihood/` and `interface/`,
  `cosmolike_core/cosmolike_notebook_utils/` (only for code that every
  project of that kind would need unchanged), or the one notebook that uses
  the code. A project never owns a second route: no private CAMB producer,
  prediction class, config schema (`configs/`), cache format or command-line
  pipeline beside the Cobaya likelihood.
- **Thin drivers only where Cobaya has no route or a run takes hours.** The
  covariance (`covariance/compute_covariance.py`, the lsst_y1 pattern) and an
  hours-long Fisher base are the examples; a timing benchmark is a driver in
  `tests/`. A driver is roughly 70 to 200 lines that import the homes above;
  it is never a library.
- **`interface/` holds exactly two Python files, as in lsst_y1:**
  `cosmolike_<project>_interface.py` (the loader stub next to the compiled
  `.so`, copied from lsst_y1) and `cosmolike_<project>_notebook_wrappers.py`.
  Notebooks write `import cosmolike_<project>_interface as ci` and
  `import cosmolike_<project>_notebook_wrappers as nw`. Never add a third
  wrapper file (`*_components_wrappers.py`, `*_feedback_wrappers.py`, ...).
- **The notebook wrappers compute general observables.** Model them on
  lsst_y1's `xi(ntheta, theta_min_arcmin, ..., omegam=omegam, ...)`: a function
  that works at any parameter point, takes the project fiducial as keyword
  defaults, and whose docstring says what it returns, in which units and
  with which array shapes. A procedure whose meaning lives in one notebook
  (a study loop, the plot of one report, saving that notebook's arrays)
  belongs in that notebook, next to the markdown that explains it. A
  general function stays in the wrappers even if only one notebook calls it
  today; its docstring then says when to use it in general.
- **Docstrings open with background.** Before the argument list, say which
  notebook or step calls the function, what data it handles and where they
  come from (which simulations, who produced them, what one vector or row
  is), and what the caller does with the result. Define every term of art
  at first use. "Reads explicitly labeled independent joint vectors" means
  nothing to a student who does not know which simulations exist.
- **Never run the code a port came from.** A project ported from an
  external code (des_3pcf from fastnc and the Y3 aperture integrator) never
  imports, executes or subprocess-runs that code, not in notebooks, tests or
  generator scripts. Validation uses saved JSON fixtures that record the
  source commit.
- **Notebooks that read `likelihood.last_datavector` evaluate with
  `cached=False`.** Cobaya serves a revisited point from its state cache
  without calling `logp`, and the attribute then still holds the previous
  point's vector.
- **Design conversations stay out of git.** Briefs and replies exchanged
  between agents (Claude, Fable, Sol) live in a scratch folder; if one lands in a
  commit, remove it with a new commit.
- **`to_reproduce/` stays local.** The repository-root `.gitignore` keeps
  the maintainer's local `to_reproduce/` folder out of every repository,
  the SBU-COSMOLIKE fork included; never force-add it. No tracked file of
  Cocoa, Cosmolike Core or a project reads it or sends readers to it;
  committed records that name it as provenance stay unchanged.

### Physics consistency (a required step in every project review)

Projects are consistent with each other: the same physics input is computed
the same way in every project, and lsst_y1 is the reference (golden rules 5
and 6, which also fix the numerical comparison of the shared quantities).
Every project review therefore diffs the likelihood base (`get_requirements`,
`set_cosmo_related`, `initialize`, the EMUL2 branch) and the EXAMPLE yamls
against lsst_y1 and against the other projects, and reports a table of
physics choice x project. A difference without a project-specific reason is
an important finding, not a footnote. Inputs to diff:

- Growth factor: `sqrt(P_lin(z, k) / P_lin(0, k))` at `growth_k = 0.05/Mpc`,
  never `sigma8(z)` or another proxy.
- Cold-matter power on each theory route (in EMUL2: emulmps with
  `cold_power: eisenstein_hu`).
- P(k) grids and `kmax`.
- Distances and the H0 conversion.
- Every use of `sigma8` and `S8`.
- `Omega_X(z)` and the neutrino convention.
- `IA_code` and `IA_model`.
- Non-Limber settings and the Fisher early-exit rule.
- CAMB baseline settings.
- Fisher settings.
- Emulator support enforcement: the prior block on sampled parameters and
  the `background_caps` likelihood on derived `H0`, `omegam` and `omegab`.
- The feedback route.
- Unit conventions.
- Settings left to a default.

## Emulator accuracy and cheap FoM tests: keep their purposes separate

These rules apply to every project's `tests/` and the shared
`shared_test_units/` machinery. Follow LSST Y1's project structure and the
shared Fisher implementation. The method is explained in
`projects/lssty1xdesi/notes/fisher_machinery` (an exception: lsst_y1 has no
Fisher note). Do not add a second Fisher engine, plotting script or benchmark
framework per project.

### EMUL2 must never calculate with CAMB

- EMUL2 uses emulators for matter power, background distances, acoustic-scale
  conversion and CMB spectra when requested; derived `sigma8` and `S8` also
  come from the emulator predictions. There is no background-only CAMB
  exception. This holds for MCMC, Nautilus, minimization and profile inputs,
  their notebook consumers, and the EMUL2 candidate in accuracy tests.
- CAMB belongs in explicit reference calculations, plain CAMB evaluations
  and CAMB postprocessing. An isolated matter-power comparison that retains
  CAMB for other quantities is not validation of an EMUL2 pipeline.

- Inspect the resolved theory providers and nested backends, not just the
  filename or `use_emulator` flag. Reject a CAMB theory block or an emulator
  configured to call CAMB in an EMUL2 run. Check the providers of derived
  outputs: an unassigned `sigma8` can silently request transfer functions.
- Validate changed emulator routes with the prediction-distance statistic
  below and measure ten changing points after warmup before a long run.

### Emulator accuracy is an ordinary chi-squared calculation

- Use the saved benchmark configuration, mask and covariance. The standard
  comparison uses 25 broad and 25 focused draws per configuration with the
  cosmology and nuisances varied together. Save the seed and complete point
  coordinates for reuse. Keep earlier fixed-nuisance comparisons labeled with
  their actual coverage. The changing theory route is the candidate emulator.
- Both predictions use the project's MCMC settings (golden rule 3). Inspect
  and record the effective configuration after programmatic overrides:
  reading the source YAML alone missed hidden `AccuracyBoost=3` and
  `k_per_logint=50` overrides. The saved Fisher of `tests/fisher_reference`
  only picks the focused points and draws the contours.
- Compare matched physical prescriptions using
  `delta_d = d_emulator - d_CAMB` and
  `delta_chi2 = delta_d.T @ C_inverse @ delta_d`
  on the same retained entries. The difference of observed-data chi-squareds
  contains a linear residual term and is not this emulator-error statistic.
- Load a saved approximate, nuisance-marginalized Fisher reference for the
  contours and focused region. Preparing that reference is separate work;
  an emulator test must not recompute derivatives, redraw focused points or
  rebuild the reference. It is a Gaussian approximation, not an MCMC posterior.
  Do not add source-tree hashes, live-configuration comparisons or automatic
  invalidation/rebuild machinery to this fixed benchmark. Retain ordinary
  checks that the saved files can be read and their array dimensions agree.
- Approximate contour accuracy must not gate valid broad or focused model
  comparisons. Report contour limitations separately; do not discard the
  focused points because a FoM tolerance was missed. Report failed model
  evaluations separately from finite large errors. Use the shared plotting
  function and the project's plain-text name, with the agreed cuts and bins.

### The emulator-friendly region for tests

A test sample is a saved set of parameter points that a test evaluates.
Every point of a sample lies inside the box below and inside the project's
analysis priors. The samples are:

- the focused points (posterior or Fisher draws) and the broad points (prior
  draws) of golden rule 1, for ΛCDM and w0wa;
- the N-models points, the random-model stress points of each project's
  accuracy test;
- the points of the emulator comparison (E5).

Fixed points, such as frozen single-point references and covariance
examples, are not samples, and this box does not apply to them.

When a test builds a sample, it rejects a draw outside the box and uses the
next draw in its place. It never moves a draw to the edge. When the
calculation fails at a point inside the box, the sample keeps the point. The
test reports it as a failed evaluation and never redraws it.

| Parameter | CAMB examples | EMUL2 examples and E5 |
| --- | --- | --- |
| Ωm | 0.2 < Ωm < 0.475 | same |
| 10⁹A_s | 1.0 < 10⁹A_s ≤ 3.5 | same |
| H0 | H0 < 85 | same |
| n_s | 0.89 ≤ n_s ≤ 1.04 | same |
| Ω_b h² | Ω_b h² < 0.035 | same |
| m_ν | fixed at 0.06 eV | same |
| w0 | −2 < w0 ≤ −0.01 | −1.35 ≤ w0 ≤ −0.01 |
| w0 + wa | −3 ≤ w0 + wa < −0.4 | −3 ≤ w0 + wa ≤ −0.7 |

The CAMB column is the box of the CAMB example yamls. The EMUL2 column adds
tighter w0 and w0 + wa limits for the H(z) distance network of the hybrid
emulator. The m_ν row is Cocoa's standard neutrino mass. E5 draws its points
in the EMUL2 column and evaluates both routes at each point. E5 also keeps
only points whose CAMB σ8 lies in 0.6 ≤ σ8 ≤ 1.0 (`SIGMA8_WINDOW` in each
project's `tests/compare_emulator_camb.py`).

Every example with a test sample must keep its priors inside its column. The
golden rule 1 and N-models samples read the limits from the example yaml's
priors. CAMB examples carry the Ω_b h² limit as the `emulator_omegabh2_cap`
prior. EMUL2 examples also carry the w0 and w0 + wa limits as the
`emulator_w_cap` and `emulator_w0pwa_cap` priors (`EMULATOR_BOX_CAPS` in
`shared_test_units/emulator.py`). E5 reads its benchmark yaml in
`tests/fisher_reference/`, cuts it to this box in code
(`_matter_emulator_configuration`) and applies every `emulator_*` prior of
the matched EMUL2 example. Changing a value falls under golden rule 16.

### Cheap FoM convergence is its own numerical test

- The screen (`tests/check_fom_convergence.py`, shared code in
  `shared_test_units/`) starts with one full Fisher matrix at ordinary
  sampling controls, with derivative early exits disabled. Use three short
  global refinements. An extensive search for the cheapest derivative
  settings would spend more time than the forecast saves.
  Higher, Highest and Highest+1, or the configured refinement ladder,
  reuse the selected derivative columns as described below.
  Each stage reports three targets: (w0, wa); (A_s, Omega_m)
  with w0 and wa marginalized; (A_s, Omega_m) with w0 and wa fixed (LCDM,
  only at the fiducial w0 = -1, wa = 0).
- Every derivative uses the ordinary multipole cap with all active
  non-Limber early exits disabled (rule 2). The ordinary MCMC likelihood
  and E5 comparisons retain their measured early-exit tolerances.
  Marginalize nuisance parameters with the shared Fisher machinery.
- Reuse the shared nuisance-derivative batching and validated theory-cache
  path. Nuisance-only changes do not require new CAMB spectra. Do not replace
  that path with blanket `cached=False` calls; keep the existing safeguards
  against reading a stale native data vector.
- Use one fixed relative step of 2.5% for nonzero fiducial parameters and
  documented absolute steps for zero fiducials. Respect parameter boundaries
  and report necessary step adjustments. Do not run an automatic half-step
  ladder to obtain a perfectly stable absolute FoM for this approximate test.
- Apply the shared noise formula (`get_stencil_noise` and
  `get_fom_noise_weights` in `cosmolike_notebook_utils/fisher.py`, derived in
  `projects/lssty1xdesi/notes/fisher_machinery`) using its required stencil
  and weights. Compute only the selected sensitive columns at higher
  accuracy. Never append the remaining columns afterward: that turns the
  cheap estimate back into an expensive full refined Fisher calculation.
  Several stencil offsets at one step are not several step-size studies.
- Report the estimated FoM change and the selected columns. Unmeasured
  higher-accuracy contributions are unknown, not zero. A full refined Fisher
  or derivative-step convergence study is a separate, explicit calculation.
  Keep deliberately raised-accuracy chi-squared convergence scans separate
  too; these rules do not remove their necessary refinement calculations.

### Verify cost and parallel execution before scaling out

- Laptop test runs: one project at a time and BLAS=1. Guideline: two MPI
  ranks with four native OpenMP threads per rank; the user adapts it (a
  thread cap for the session, a run on battery), and the user's choice
  wins. Verify the
  native thread count after likelihood initialization; environment variables
  alone do not prove that a later likelihood setter kept that value.
- Time the emulator benchmark and FoM test separately. Record wall time,
  actual model-evaluation counts, baseline/candidate stages and whether any
  predictions were reused. Loading contours or redrawing a plot is not a
  fresh numerical test. Check one project's timing before launching all.
- Audit the effective call path, not just CLI names: an ordinary emulator
  test must not launch Fisher construction through a default argument or a
  subprocess. Fix the shared implementation and keep project drivers thin.
- Start child programs from Python with
  `shared_test_units.worker_process.run_worker` in `shared_test_units/`
  and in a project's `tests/` folder. It takes the keyword options of
  `subprocess.run`, blocks until the child ends and returns its
  `CompletedProcess`. Do not call `subprocess.run`, `Popen`, `call`,
  `check_call` or `check_output` there; only `check_output` of `git` is
  exempt. The reason: on Linux a child starts with the CPU mask of the
  thread that launches it. With `OMP_PROC_BIND=close`, Cocoa's Linux
  setting, OpenMP binds that thread to one core, so the child would run
  all its threads on that core. `run_worker` widens the launching thread
  to the CPU set recorded when `shared_test_units` was imported, starts
  the child, then restores the thread's binding. Import
  `shared_test_units` before CosmoLike, CAMB or EE2: on Linux the import
  fails otherwise. `test_no_direct_launch`
  (`shared_test_units/tests/test_worker_launches.py`) checks the `.py`
  files of `shared_test_units/` and of the projects a run selects,
  without lssty1xdesi. It matches text, so do not write
  `subprocess.run(` or `Popen(` even in a comment.

## 1. Repository layout facts

Project files follow lsst_y1 ("Required Cocoa project layout" above).
Generated computations and figures belong in ignored `chains/`, actual
inputs in `data/`, frozen predictions in `tests/`, and survey likelihoods
in `likelihood/`, exposed through Cocoa's normal Cobaya project links.

- `set_installation_options.sh` — every user-facing environmental key:
  `IGNORE_*` (skip a package), `OVERWRITE_*`, URLs, and version pins.
- `installation_scripts/` — one `setup_*.sh` (download), one `compile_*.sh`
  (build/install), and for large datasets one `unxv_*.sh` per package.
- `installation_scripts/flags_impl_unset_keys.sh` — unsets EVERY key and
  function Cocoa defines. Kept in alphabetical order (variables, then
  functions).
- `installation_scripts/flags_derived.sh` — derived keys (for example the
  `OVERWRITE_EXISTING_ALL_PACKAGES` cascade) and `PYTHON3`/`PIP3`.
- `cocoapy311*.yml` (repo root) — conda environment files. `-linux` and
  `-osxarm` are conda-lock files; do not hand-edit locked package lists.
- `cocoa_installation_libraries/docker/` — the whovian-cocoa image recipe.
- `README.md` (repo root) — the main documentation. Project READMEs live in
  each project repository.

## 2. Bash script rules

### 2.1 Scripts are sourced, never executed

Every installation script runs via `source script.sh`. Consequences:

- Use `return`, never `exit` (`exit` kills the user's shell).
- `return 99` means "skipped because the IGNORE key is set".
- `return 55` at the end means "ran completely" — `setup_cocoa.sh` and
  `compile_cocoa.sh` cache success only on 55. Keep this line and its comment.
- Every variable and every function the script defines MUST be unset before
  returning, or it leaks into the user's shell. That is what
  `unset_env_vars` / `unset_env_funcs` / `unset_all` are for.

### 2.2 The standard script skeleton

When creating a new `setup_XXX.sh` or `compile_XXX.sh`, copy an existing one
(`setup_pyspk.sh` and `compile_pyspk.sh` are clean models) and rename. The
skeleton is:

```bash
#!/bin/bash
if [ -n "${IGNORE_XXX_CODE:-}" ]; then
  return 99
fi

if [ -z "${ROOTDIR:-}" ]; then
  source start_cocoa.sh || { pfail 'ROOTDIR'; return 1; }
fi

( source "${ROOTDIR:?}/installation_scripts/flags_check.sh" ) || return 1;

unset_env_vars () {
  unset -v URL ECODEF FOLDER PACKDIR    # every variable the body defines
  cdroot || return 1;
}

unset_env_funcs () {
  unset -f cdfolder cpfolder error      # every function defined below
  unset -f unset_env_funcs
  cdroot || return 1;
}

unset_all () {
  unset_env_vars
  unset_env_funcs
  unset -f unset_all
  cdroot || return 1;
}

error () {
  fail_script_msg "$(basename "${BASH_SOURCE[0]}")" "${1}"
  unset_all || return 1
}

# ... local helpers (cdfolder, cpfolder, ...), then the body ...

unset_all || return 1

return 55; # setup/compile_cocoa caches this script only on full completion
```

If you add a function, add it to `unset_env_funcs`. If you add a variable,
add it to `unset_env_vars`. No exceptions.

### 2.3 Error-handling contract (do not get this wrong)

`error()` prints the failure message AND runs the full cleanup (`unset_all`).
Therefore:

- A call to a helper whose failure path goes through `error()` — that is
  `cdfolder`, `cpfolder`, `cpfile`, `gitact*`, `wgetact*`, and similar — uses:

      cdfolder "${PACKDIR:?}" || return 1;

  NOT `|| { unset_all; return 1; }`. The cleanup already ran inside `error`;
  calling `unset_all` again prints `unset_all: command not found`.

- A direct command (git, tar, pip, cp without a helper) that does not go
  through `error()` uses either:

      some_command ... || { error "MESSAGE"; return 1; }

  or, when no message is wanted:

      some_command ... || { unset_all; return 1; }

- `ptop`/`pbottom` calls keep `|| { unset_all; return 1; }` (they do not
  clean up on failure).

Never `raise`/propagate by letting a command fail silently: every failure
path must either call `error` or perform cleanup explicitly.

### 2.4 rm safety

Every `rm` uses `:?`-guarded absolute variables so an unset variable can
never expand to `/`:

```bash
PRJ="${ROOTDIR:?}/projects/${NEW_PROJECT:?}"
rm -rf "${PRJ:?}"
rm -f  "${PRJ:?}"/chains/*.txt 2>/dev/null
```

Never write `rm -rf $VAR` or `rm -rf ${VAR}/` without the `:?` guard.

### 2.5 Environmental keys

Adding a key requires touching, in this order:

1. `set_installation_options.sh` — define it in the matching section, with
   the same comment style as its neighbors. Keys that default OFF are written
   commented: `#export KEY=1`. Keys the user may uncomment to skip a package
   are named `IGNORE_XXX_CODE` / `IGNORE_XXX_DATA`.
2. `installation_scripts/flags_impl_unset_keys.sh` — add `unset -v KEY` in
   case-insensitive alphabetical position, never at the end (functions go
   under `# Functions` as `unset -f`). Verify with Section 2.14's checks.
3. `installation_scripts/flags_derived.sh` — only if the key participates in
   a cascade (for example each `OVERWRITE_EXISTING_XXX_CODE` is set to 1 when
   `OVERWRITE_EXISTING_ALL_PACKAGES` is set).
4. If a new setup/compile script consumes it: add the script name to the
   matching array (`CORE`/`THEORY`/`ML`/`LIKELIHOOD`) in `setup_cocoa.sh`
   and/or `compile_cocoa.sh`. Adding or removing a list entry is safe: the
   cache file rebuilds automatically when the list length changes.
5. If the key's script clones or downloads into `external_modules/code` or
   `external_modules/data`: add the destination folder to `Cocoa/.gitignore`
   (Section 2.12). This step is as mandatory as the other four.

### 2.6 Version pins

- Every external repository is pinned with a trio:
  `XXX_URL`, `XXX_NAME`, and exactly one of
  `XXX_GIT_COMMIT` / `XXX_GIT_BRANCH` / `XXX_GIT_TAG`.
- Precedence when more than one is set: COMMIT beats BRANCH beats TAG.
  An accidentally active `XXX_GIT_BRANCH="main"` silently unpins the package.
- Release rules (every dependency pinned, debug keys commented): Section 4.
- Before writing a tag into this file or the README, confirm it exists:

      git ls-remote --tags <URL> | grep <tag>

### 2.7 The internet invariant (strict)

- `setup_*.sh` and `unxv_*.sh` MAY use the internet (git clone, wget,
  pip index access, emulator model-file downloads).
- `compile_*.sh` MUST NEVER use the internet. They may run on compute nodes
  without network access. Compile-time pip installs use exactly:

      ${PIP3:?} install "${PACKDIR:?}" \
        --no-dependencies \
        --prefix="${ROOTDIR:?}/.local" \
        --no-index \
        --no-build-isolation

- If a package downloads data files on first use (some emulators do),
  trigger that download in its `setup_*.sh`, never at compile or run time.
- If a step needs both installing and downloading, put the whole step in
  setup — do not split it into compile.

### 2.8 pip dependency rules

- Runtime Python dependencies of packages installed with `--no-dependencies`
  are seeded in the `PIPCP` array of
  `installation_scripts/setup_pip_core_packages.sh`, pinned by version.
- `.local` site-packages SHADOWS the conda environment. Before adding any
  package to `PIPCP`, run in the cocoa environment:

      pip install --dry-run --prefer-binary <the full PIPCP list>

  If any already-pinned package (numpy, scipy, scikit-learn, matplotlib,
  pandas, typing-extensions, ...) appears in the "Would install" line, add an
  equal-version guard pin to `PIPCP` instead of letting pip upgrade it.
- Determine a package's real runtime dependencies from its `import`
  statements, not from `requirements.txt` (which mixes in test/docs tools).
- The `PIPCP_HASH` sentinel hashes the array: editing the array automatically
  triggers reinstall on the next setup run. Do not bypass it.

### 2.9 Developer SSH mode

`SWITCH_TO_DEV_MODE=1` switches clones of repositories the team owns from
https to SSH. The mechanism is a small local `devurl()` function copied into
each consuming setup script (yes, copied — see rule 0.1):

```bash
devurl() {
  # SWITCH_TO_DEV_MODE=1: rewrite GitHub https URLs to their ssh form
  local U="${1:?}"
  if [ -n "${SWITCH_TO_DEV_MODE:-}" ]; then
    case "${U}" in
      https://*github.com/*) U="git@github.com:${U#*github.com/}" ;;
    esac
  fi
  echo "${U}"
}
...
URL="${XXX_URL:-"https://github.com/CosmoLike/xxx.git"}"
URL=$(devurl "${URL:?}")
```

Apply it ONLY to repositories the team has write access to (CosmoLike/SBU
organizations, emulator-training repos). Third-party upstream codes are
cloned via plain https with no `devurl`.

### 2.10 Misc script facts

- Lists of items in scripts are written as bash arrays with loops, not as
  long repeated sed lines — but never loop across DIFFERENT scripts (rule 0.1).
- **Run commits inside the cocoa environment** (`conda activate cocoapy311`,
  then `source start_cocoa.sh`) in the main cocoa repository and in the
  project repositories (every project uses Git LFS: check `filter=lfs` in
  its `.gitattributes`). Their hooks and filters need `git-lfs` on PATH and only
  the environment provides it: a plain-shell commit in the main repository
  still lands, but its post-commit hook fails with "'git-lfs' was not
  found". The same applies to any hook- or filter-running operation
  (checkout, merge, pull); read-only commands (log, diff, status) work
  from any shell.
- After a squash merge, delete the local topic branch with
  `git branch -D <branch>` (`-d` refuses: squash-merged branches never look
  merged to git) and start the next branch fresh from updated `main`.
- **NEVER `git push --force`** (including `--force-with-lease`), and never
  hand the user such a command. When a remote topic branch is out of date
  (for example the pre-squash leftover of a merged branch), the maintainer
  deletes it on GitHub and the local branch is pushed plain.
- **NEVER `git commit --amend`.** Follow-up fixes go in a new commit: the
  maintainer may push the branch at any moment, and an amended commit
  then conflicts with its pushed twin at the next `git pull`.

### 2.11 Conservative version policy (Python, NumPy, everything)

Cocoa deliberately runs OLD, known-good versions. Never upgrade a version as
a side effect of another task, and never pick "latest" when adding a pin.

- Python stays at the pinned version (`export PYTHON_VERSION=3.11` in
  `set_installation_options.sh`) until that version is within about a month
  of its upstream end-of-life; only then does Cocoa move to the next minor
  (3.11 → 3.12, and so on). Until that point, do not propose newer Pythons,
  and the migration itself is a maintainer-led task, never a side effect.
- NumPy is capped BELOW 2.0: `COCOA_NUMPY_VERSION` in
  `setup_pip_core_packages.sh` is `1.26.3` (`1.23.5` under
  `COCOA_FORCE_NUMPY_1_23`), and 1.26.x is the permanent maximum. NumPy 2.x
  breaks the compiled stack (CARMA/cosmolike bindings, older scipy/numba
  wheels). That is why `numpy==${COCOA_NUMPY_VERSION}` is repeated inside
  the pip commands in that script: pip must never get a chance to resolve
  `numpy>=2` on its own.
- The same idea applies to every package: when a new dependency is needed,
  pin the oldest version that works with the already-pinned stack, not the
  newest release. Emulator model files are often serialized against one
  exact library version (BCemu loads its trained files only with
  `smt==1.0.0`; other versions are incompatible).
- Version bumps are a deliberate maintainer task of their own (tested on
  Linux and macOS, conda-lock files regenerated) — never bundled into a
  feature or bugfix change.
- ENFORCEMENT — be obsessive about this. The policy only holds if versions
  are locked tightly everywhere a resolver runs, above all in
  `setup_pip_core_packages.sh` and the conda ymls:
  - Every entry you add to `PIPCP`/`PIPCPFR` carries an exact `==` pin.
    Never an unpinned name, never `>=`, never a range: any of those is an
    open door for pip to upgrade the stack later.
  - A pin that exists in both a conda yml and a pip array must be the SAME
    version in both places; they protect each other.
  - Before AND after touching these files, run the Section 2.8 dry-run; a
    pinned package in its "Would install" line is a bug in your change.
    Never accept the upgrade, never "fix" it by bumping the existing pin.
  - The same discipline applies to conda recipe edits: adding a package to
    a yml without an exact version lets the solver move other packages.
    Pin the addition and confirm the solver keeps everything else fixed.
  - If a task appears to REQUIRE upgrading a pinned package, do not do it:
    report the conflict to the maintainer and stop. An upgrade that
    violates the intent of `setup_pip_core_packages.sh` or the conda
    recipes is never an acceptable side effect, even if it makes the task
    "work".

### 2.12 .gitignore review for installed packages (quite important)

Every `setup_*.sh` clone destination and every `unxv_*.sh` data folder
under `external_modules/code/` and `external_modules/data/` MUST have a
matching entry in `Cocoa/.gitignore`.

Why this matters: cloned packages are full git repositories. If one is not
ignored, a user running `git add --all` in Cocoa stages that directory as a
bare gitlink — an accidental submodule with no `.gitmodules` entry — which
commits an unusable pointer and breaks everyone else's clone. Users must
always be able to run `git add --all` safely; the `.gitignore` is what
guarantees that.

Rules:

- When adding a package, add its destination folder to `Cocoa/.gitignore`
  next to its neighbors, using the DEFAULT `XXX_NAME` value (the entry
  cannot follow a user's rename). Example entries from the baryon work:

      external_modules/code/baryon_suppression
      external_modules/code/pyspk
      external_modules/code/bcemu

- Data folders get `external_modules/data/<name>` entries; families may use
  a wildcard (`external_modules/data/roman*`), matching the existing style.
- Verify after running the new setup script, from the repository root:

      git check-ignore -v "external_modules/code/<folder>"
      git status --porcelain | grep external_modules

  The first must print the matching rule; the second must print nothing.
- Review this whenever a script's destination folder is added or renamed —
  a renamed `XXX_NAME` default silently orphans the old `.gitignore` entry.

### 2.13 Science packages: always install the Cocoa way (the getdist pattern)

When a task or a user needs a new scientific package — a cosmology code, an
emulator, a sampler, an analysis tool — NEVER suggest `pip install <pkg>`
into the environment. The answer is always the key mechanism in
`set_installation_options.sh`, with `getdist` as the reference example:

- Keys (set_installation_options.sh):

      #export IGNORE_GETDIST_CODE=1 #dev getdist with code tweaks
      export GETDIST_URL="https://github.com/cmbant/getdist.git"
      export GETDIST_GIT_COMMIT="ff477beea2e7e2231a3de4941bdc3d64bd1f0bb4"
      export GETDIST_NAME="getdist"

- `setup_getdist.sh` clones the pinned commit into
  `external_modules/code/getdist`; `compile_getdist.sh` pip-installs that
  clone offline into `.local` (Section 2.7 flags). Both are wired into the
  runner arrays, and the destination is gitignored (Sections 2.5, 2.12).

Why this is non-negotiable: scientists-as-developers break backward
compatibility ALL the time. A directly pip-installed package floats with
upstream and silently diverges between users and machines; the key
mechanism pins an exact commit, so every Cocoa installation is identical
and a breaking upstream change can never reach users until the maintainer
deliberately moves the pin (Section 2.11).

Consequences:

- Adding a science package = the full recipe: pin-trio keys + IGNORE key,
  setup (and, if offline-installable, compile) scripts, flag bookkeeping,
  runner lists, `.gitignore`, and PIPCP pins for its runtime dependencies.
  There is no shortcut version of this.
- The rule extends to documentation and support answers: when a README or
  a reply explains how to get a package, it shows the key block to
  enable/add — it never tells users to `pip install` the package directly
  (the theory-block READMEs carry an explicit warning about this).

### 2.14 Environment hygiene: the shell must be clean after stop_cocoa.sh

Cocoa is obsessive about leaving the user's shell exactly as it found it:
after `source stop_cocoa.sh`, the environment must be indistinguishable
from before `source start_cocoa.sh`. Hygiene has three mechanisms, and
every variable belongs to exactly one of them:

- per-script `unset_env_vars`/`unset_env_funcs`/`unset_all`
  (Sections 2.1–2.2) clean the names a script defines for itself;
- `flags_impl_unset_keys.sh` (sourced by `stop_cocoa.sh`) UNSETS every
  Cocoa-invented exported key (from `set_installation_options.sh`,
  `flags_derived.sh`, `start_cocoa.sh`) that deliberately survives across
  scripts until stop;
- `flags_save_old.sh` / `flags_recover_old.sh` handle variables that
  ALREADY EXIST in the system and that Cocoa merely modifies (`PATH`,
  `LD_LIBRARY_PATH`, `PYTHONPATH`, `C_INCLUDE_PATH`, `LDFLAGS`,
  `OMP_NUM_THREADS`, `OMP_PROC_BIND`, `CUDA_VISIBLE_DEVICES`, ... — 21 in
  total, mirrored between the two files). `start_cocoa.sh` saves each into
  `OLD_<NAME>` (with the sentinel value `"x"` meaning "was unset");
  `stop_cocoa.sh` restores the saved value (or unsets, on the sentinel)
  and drops the `OLD_` copy. These variables must NEVER go into
  `flags_impl_unset_keys.sh`: a blind unset would destroy the user's own
  pre-Cocoa value instead of recovering it.

Rules:

- When adding a variable, first decide its class. A name Cocoa invents
  (keys, pins, `IGNORE_*`, ...) goes in `flags_impl_unset_keys.sh`. A
  standard system/toolchain name Cocoa modifies goes as a matching pair of
  blocks in `flags_save_old.sh` AND `flags_recover_old.sh`, copying the
  existing `"x"`-sentinel pattern.

- Every new key gets an `unset -v KEY` line in the `# Variables` block;
  every new function gets `unset -f name` in the `# Functions` block. Add
  ALL spellings of a pin family (`_URL`, `_NAME`, `_GIT_COMMIT`,
  `_GIT_BRANCH`, `_GIT_TAG`, `IGNORE_`, `OVERWRITE_EXISTING_`) as
  insurance, even the ones not currently exported.
- Both blocks are kept in CASE-INSENSITIVE alphabetical order, and a new
  key is inserted at its position — NEVER appended at the end. The
  ordering exists so a developer can spot-check for a missing key at a
  glance; an appended block defeats that until the sort check below
  catches it.
- Verification, after any key change:

      grep '^unset -v' installation_scripts/flags_impl_unset_keys.sh | sort -cf
      grep '^unset -f' installation_scripts/flags_impl_unset_keys.sh | sort -cf

  Both must print nothing. Then the coverage check:

      comm -23 \
        <(grep -hoE '^(export )?[A-Za-z][A-Za-z0-9_]+=' \
            set_installation_options.sh \
            installation_scripts/flags_derived.sh \
          | sed -E 's/^export //; s/=$//' | sort -u) \
        <(grep -oE '^unset -v [A-Za-z0-9_]+' \
            installation_scripts/flags_impl_unset_keys.sh \
          | awk '{print $3}' | sort -u)

  Every name this prints must belong to the save/recover class — confirm
  it appears in BOTH `flags_save_old.sh` and `flags_recover_old.sh` (as of
  v4.11.5 the output is exactly `OMP_NUM_THREADS` and `OMP_PROC_BIND`,
  the two save/recover variables that `set_installation_options.sh`
  exports directly). A name in neither the unset file nor the
  save/recover pair is a hygiene bug: fix it in the class it belongs to.
- End-to-end smoke test: `source start_cocoa.sh` then
  `source stop_cocoa.sh`, then

      env | grep -E '_GIT_(COMMIT|TAG|BRANCH)=|^IGNORE_|^OVERWRITE_'

  must print nothing.

## 3. README rules

### 3.0 Imitate before you write (the governing rule)

The main README shows the house shape: the numbered Contents list with
`<a name>` anchors, the assumption paragraph followed by `**Step :one:**:`
blocks, NOTE/TIP callouts for asides, appendix FAQs for detail beyond the
main flow, tables for enumerable facts and settings (preferred to
indented `key: value` blocks), LaTeX for math. Before writing or editing ANY README in this
tree, open the main README and the closest existing page of the same kind,
and build the new page by imitating their shapes section by section. Never
compose a page fresh from prose. When a page and the main README disagree
in shape, the main README wins.

### 3.0a Put each explanation in its owning page

| Page | What belongs there |
|---|---|
| Cosmolike Core READMEs | The physics, the code, the generic method and the shared Running section of each shared check, and one sentence that each project tests it in its own tests guide. No per-project results (Δχ², point counts, timings) in tables or sentences. |
| Project `README.md` | Short summaries of tests and covariance capabilities, linking to their guides. No repeated test commands, accuracy discussion or covariance compilation steps. |
| `tests/README.md` | Opening bullets for data-vector checks, covariance checks and optional studies, followed by the test entry points. |
| `tests/data_vector/README.md` | Likelihood checks, commands, reference inputs and the reasons for numerical defaults. |
| `tests/studies/README.md` | The optional-study FAQ, reproduction commands, measured comparisons and figure explanations. |
| `covariance/README.md` | Covariance compilation, CLI and notebook workflows, numerical controls, outputs and physical limits. |

- Introduce optional studies in the opening bullets of `tests/README.md`,
  not in the data-vector guide or a trailing TIP. Say what the study
  measures and how to run it; omit explanations of pytest filename
  discovery and other implementation bookkeeping.
- Keep ordinary figures and their generators in `tests/data_vector/`.
  Keep study generators in `tests/studies/` and their published figures
  and records in `tests/studies/results/`. Shared test infrastructure
  can stay in `tests/`. Moves update links, script imports and the paths
  results are published to.
- Published runtime tables live in Cocoa's main README. Other pages name
  it (in words when they are in another repository); do not copy timing
  numbers or speedup factors into every project.
  A routine timing check does not authorize updating the published table.
- Put the CLI-versus-wrapper warning in the covariance guide, not at the
  top of the project README. Explain the current build choices without
  repeating the retired `COSMOLIKE_AGGRESSIVE_MODE` history in every guide.
  This is a documentation rule; it does not remove compiler safeguards.
- Apply shared layout corrections across the project family, preserving
  each project's actual capabilities. Do not insert another project's
  caveat into a local study merely to make the pages identical.
- Refer to a page in another repository of the group (Cocoa, the
  Cosmolike core, a project, an emulator repository) in words, not by a
  link: "the Cosmolike Core README, FAQ 'Which accuracy settings are
  available?'". A URL or a relative path into another repository breaks
  when the organization, the repository name or the branch changes, and a
  move into the CosmoLike organization would have to find and fix every
  one of them. Links inside the same repository, to papers and to
  third-party documentation stay links. Clone and download commands keep
  their URLs (Section 4, item 6). Replace an existing cross-repository
  link with the same wording when you edit its section.

### 3.0b The layout of a data-vector test guide

Guidance for `tests/data_vector/README.md` (cosmolike-dev skill,
"Designing a data-vector check"); a guide departs from it where a check
needs to.

- Group the numerical-accuracy checks by cosmology, then by question
  ("Numerical accuracy in ΛCDM", "Numerical accuracy in w0waCDM"), and
  give twin sections in the two groups the same layout and wording.
- A check's section in these groups usually has, in order: an
  introduction saying what it tests and why; its settings table;
  "Cosmologies and nuisance parameters", with a triangle plot of the
  points it evaluates or a link to the section that shows them; its
  results and, when it chooses a setting, the selection rule;
  "Running ...". Checks grouped under one question (the non-Limber
  checks) share the group's introduction, summary table and
  "Running ..." section, and each keeps its own introduction, points and
  results. A group introduction lists its checks as numbered steps, each
  with its link and one line saying what it tests; results first appear
  in the guide's summary table and the check's own section.
- Name and describe a test by what it measures, in the words of the
  guide's summary and first sections (the same name for the same point
  or setting throughout). State a check's genuine limits with the check
  that covers each; leave out sentences that only state the obvious, and
  say what a test measures rather than what it "asks".
- Explain before use, for an advanced undergraduate: define each term
  and each setting a test varies (what it is, what it does, which way is
  more accurate) at its first use rather than "below", and give the
  reason a test varies something before describing the test. In rows and
  captions, name each setting with its value rather than "those three"
  or a tuple the section has not defined.
- Prefer names that say what is tested over the engine or code path
  that computes it, except when the check compares named
  implementations; keep completeness words ("complete", "remaining") for
  sections that cover every setting.
- A results table's caption says what each row and column is and the
  settings of both sides of a comparison (numbering and placement:
  Section 3.1). Put a marker line `<!-- results: KEY -->` before each
  generated table's caption. Write a new table's formatter in
  `shared_test_units/readme_tables_*.py`, not in the project's driver. In
  a project without the driver, copy values from the record.
- Results and recommended or selected settings go into the generated
  tables (rule 9), not into prose or a code block. Add a column or row
  to the generated table that already holds the key, or a formatter that
  reads the value from the code constant, yaml or record that sets it.
  A list or block that explains how a test runs (an order of
  candidates, a fixed configuration) may stay.
- Each "Running" section writes its commands out, thread exports
  included. Prefer writing a command that differs across projects only
  by the project name once, in the shared test units README of
  Cosmolike Core, as `projects/${COCOA_PROJECT:?}/...`; that Running
  section sets `export COCOA_PROJECT=<project>` next to its thread
  exports, and the project guide names the section and the value and
  keeps rule 14's order of scripts.
- Keep the prose true when a new run changes the tables: prefer the rule
  that picks a point or setting to what it picks today ("the broad point
  with the largest MCMC distance"; naming points: Section 3.1), and leave
  out details that add no meaning and change when a test is revised
  (point counts, seeds, script internals, timings, the machine and rank
  layout), in captions and headers too. When a table needs a reading
  guide, follow it with "How to read Table N": the selection rule and
  which rows answer which question, not what the table shows today.

### 3.1 Writing style (mandatory)

- Golden rule: **"less is more, and when you need more — put it into an
  appendix."** The main flow is commands; explanations go to appendix FAQs.
- Concrete actions only. No adjectives, no marketing ("faster", "robust",
  "powerful" — delete on sight). Describe what a command does, literally.
- TIPs in the main flow are pure signposts: "If X happens, see the appendix
  [FAQ: ...]" — zero inline explanation.
- Notes explaining command flags are flag-first, one item per flag:
  `` `--flag value` ``: imperative action. Do not re-enumerate in prose what
  the command block already shows.
- Appendix FAQ titles are humble: "How can users deal with X (Platform): a
  possible cause" — never claim the only cause.
- A conceptual FAQ answers the question in short paragraphs or a table.
  A procedural FAQ uses `**Step :one:**:` blocks after its assumptions.
- Every command flow uses `**Step :one:**:` blocks — ALWAYS, even
  when there is a single step. A bare command block with a lead-in
  sentence is not a flow.
- Explain runnable actions with labelled steps and give each action its
  own command block. Never combine Evaluate, a `--check`, MCMC and Nautilus
  launches in one bash fence, or combine minimization and profiling there.
  A multiline command with continuation backslashes is still one action;
  the grouped environment exports described below are one setup task.
- Distinguish alternatives from required sequences. Even alternatives
  listed under the same step need separate, labelled command blocks:
  copying one block must run only the chosen action. Do not number MCMC
  and Nautilus as if users must run both.
  Explain dependencies before the dependent step, such as completing a
  minimization before profiling its saved minimum. Apply the same layout
  to Slurm submission examples.
- Every workflow states its environment and working directory. Include
  `source start_cocoa.sh` in installation or activation flows. Sampler
  subsections assume Cocoa is activated but repeat their full CPU setup
  as Step 1; "with the same CPU environment" is not a substitute.
- A step represents one task, not one shell variable. Thread setup is
  one step with a grouped command block for Linux and one for macOS,
  matching the main README. Include `OMP_NUM_THREADS`, `OMP_PROC_BIND`,
  `OMP_PLACES`, `OMP_DYNAMIC`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS`.
  Linux uses `OMP_PROC_BIND=close`; macOS uses `disabled`. A Slurm example
  substitutes its allocated thread count without splitting the exports
  into six steps. In each hybrid sampler workflow, follow thread setup
  with the Linux-only `export CUDA_VISIBLE_DEVICES=""`, then the launch.
  Keep these settings visible even when an earlier evaluation example
  already sets them. A summary linking to a guide needs no setup flow.
- Separate environment setup from execution in test and study guides too.
  Do not prefix `python`, `pytest` or MPI launches with inline OpenMP/BLAS
  assignments. A custom-output example changes only the run command;
  it reuses the preceding Linux/macOS setup step.
- Table rows are atomic: one item per row (one test, one knob, one
  file), so an item number maps to exactly one row. Do not condense
  ("1-4", "NLA and TATT" in one cell); expand instead. Checks and
  configuration are different columns: NLA/TATT is configuration
  (write "IA modeling: NLA"), a race test is a check (write "race
  condition (OpenMP threading)", never bare "race").
- Name things by physics, never by internal bookkeeping: "cosmic
  shear", "3x2pt", "6x2pt" — not "example1"/"example2". Example
  numbers may appear only where the reader touches the actual file
  (a `test_example1.py` filename, an `example1.dataset` path).
- A README with more than three sections opens with a numbered
  Contents list linking `<a name>` anchors placed on each heading
  (the main README pattern).
- One topic = one TIP (a tip may contain two numbered solutions; do not
  split into two tips).
- A paragraph must not carry what a display shows better. Commands go
  into code blocks (the main README's mpirun blocks are the model);
  settings with values, enumerable facts and measured numbers into
  tables, preferred to indented `key: value` blocks; sequences of
  actions into numbered lists. In a test guide, results and selected
  settings follow Section 3.0b. NO-GO: "(cosmolike accuracyboost 2,
  integration_accuracy 10, lmax 200000, kmax_boltzmann 40; CAMB
  AccuracyBoost 2, k_per_logint 50)" buried inside a sentence. GO: a
  short sentence that names the table.
- Paragraph size: about six rendered lines is the ceiling. A
  ten-line paragraph that chains a mechanism, a report format, a
  cost estimate, and an activation switch is four paragraphs (or a
  numbered list plus two short paragraphs) pretending to be one.
- In test READMEs, lead with the purpose, settings, measured result and
  command. When a section is verbose, aim to remove about 10% of its words
  by cutting repetition and implementation narration. Preserve definitions,
  essential equations, failed checks and instructions needed to run it.
  Explain which accepted settings carry forward to the next accuracy check;
  distinguish those settings from the higher-accuracy reference.
- Break a dense accuracy explanation by control: interpolation,
  integration, and matter-power sampling. Use short bold labels,
  separate runnable code blocks and compact tables for counts. Keep
  detailed level-to-node mappings in one FAQ and link to it.
- Math is LaTeX, settings are code spans. Write $\Delta\chi^2 < 0.2$,
  never the bare words "chi2 < 0.2", and never bare $\chi^2$ for a
  drift or accuracy quantity (the $\Delta$ says the value should be
  zero; bare $\chi^2$ stays only for the raw statistic); write
  `accuracyboost: 2`, never accuracyboost 2. Inside command blocks
  and quoted terminal output keep everything verbatim. In table
  cells never put a raw | inside math: use \lvert and \rvert for
  absolute values, or the pipe breaks the table.
- Every number names its quantity where it stands. Write
  "$\Delta\chi^2 = 0.34$" and "at most $\lvert\Delta\xi_+\rvert/\sigma
  = 0.050$", never "gives 0.34" or "at most 0.050 sigma". A table column
  of numbers carries the quantity in its header ("$\Delta\chi^2$,
  LSST-Y1"), not only in the sentence above the table: a reader who lands
  on the table must know what the numbers are, and ranges say over what
  they run ("lowest to highest lens bin").
- Quote measured and computed values with two significant digits
  ("from 0.024 s to 0.025 s, +5.9%", 44), but a $`\Delta\chi^2`$ of 1 or
  more with two decimals (3.50, 12.64; integers from 100), and one below
  1 with two significant digits (0.29, 0.013). Write values below 0.01
  in size in scientific notation ($`1.1\times10^{-11}`$). Keep a third
  digit only when rounding would hide which side of a limit a value lies
  on (0.199), and never round a maximum down. Settings, parameter values
  and counts keep their digits; records, logs and test output are
  outside this rule. `shared_test_units/readme_format.py` (`dchi2_text`)
  implements this rule for the generated tables.
- GitHub math: write inline math as $`...`$ (dollar-backtick) whenever
  it touches a bracket or punctuation; a plain $w(\theta)$) does not
  render. Keep percent signs outside math: GitHub passes \% to the
  renderer as %, which LaTeX reads as a comment, so "$-0.7\%$ to
  $-1.5\%$" renders as "-0.7 to -1.5" and the reader sees a different
  quantity. Write -0.7% as plain text. Display equations go in a
  ```math block.
- Avoid `\operatorname` in README math: the reader's renderer rejects it.
  Use portable notation such as `\mathrm{diag}` and define it in words.
  Check math separately from Markdown links and tables; a successful
  Markdown render alone does not verify the equations.
- Explain formulas for a student. Keep meaningful factors visible and say
  what each does: `100 \times \frac{1}{2}`, not `50`, where 100 converts
  to percent and one-half avoids counting both the loss and the gain.
  Define each symbol and what each index visits, and say what each sum
  adds. Do not substitute prose such as "both sums run over cells" for
  those definitions.
- A list item is one short clause: the action, nothing else. The
  reasoning ("so the chi2 against it is zero by construction") moves
  to a sentence after the list that refers back to the steps.
- Numbered lists count 1, 2, 3 with no gaps and no grouped items:
  the renderer recounts an ordered list, so "5. -8." followed by
  "9. -14." renders as "6.", "7." and the printed numbers lie.
  Grouped ranges belong in a table.
- READMEs name only what users type or open: commands, files,
  folders, yaml keys. Never internal python function names (naming
  the function that implements a check helps nobody); a pytest
  selector inside a command (`-k nmodels`) is part of the command
  and stays.
- Operational caveats (a pager swallowing output, a platform quirk,
  anything of the form "if the terminal does X, do Y") are
  `> [!NOTE]` or `> [!TIP]` callouts, never body paragraphs.
- Banned words in READMEs (user-vetoed): "suite" (say "the tests"),
  "fixture"/"fixtures" (say "saved test inputs" or name the actual
  cosmologies and settings), and "keypress" (say what is pressed, e.g.
  "until space or enter is pressed"). Literal paths and code identifiers
  stay as the code spells them.
- Titles never repeat the repository name: inside the lsst_y1
  project the tests page is "Unit tests for the likelihoods", never
  "Unit tests for the lsst_y1 likelihoods". The repository already
  scopes its pages.
- The Contents list explains the appendix, as in the main README: group
  the appendix sections under headings that name their topic, such as
  `# Appendices about <topic> <a name="appendix_<topic>"></a>`, and list
  each group with its sections as a nested numbered list. A bare
  "Appendix" heading or Contents line does not explain them.
- FAQ titles are short, simple questions ("FAQ: Do the tests keep
  their own data?"); a compound question ("How do the tests keep
  their own copy of configurations and data?") is cut down and the
  detail moves to the body.
- Each check family gets a concept section ("Accuracy checks") that
  says what is measured, and a "Running ..." subsection under it
  that opens directly on the `**Step :one:**:` blocks.
- Coined labels are defined at first use or replaced with everyday
  words: "stored"/"reference" instead of decorative "frozen" (the
  `frozen/` path stays literal, with one sentence at first mention
  saying what the snapshot is); "the fiducial evaluated on its own
  vs after nine other cosmologies" instead of "fresh vs 10th-of-10";
  "accuracy parameter" or "setting" instead of "knob". Headings and
  column titles follow the same rule ("MCMC setting against the
  high-accuracy result", not "selected → finer"); when a title keeps
  a term such as "focused", define the term next to the table.
- Counts name their members: "cosmic shear, 3x2pt, and 2x2pt", never
  "the three probes"; "NLA and TATT", never "both IA models".
- Sentences lead with the subject and action, in active voice with
  the actor named ("The test compares...", not "... are compared").
  Keep a clear passive when the data or value is the topic: never
  name a container ("the figure", "the table") as the actor just to
  avoid it;
  fronted contrast
  openers ("Instead of the one frozen fiducial point, this
  check...") are rewritten as direct statements with the contrast at
  the end or dropped.
- Explanations restate their setup in place ("Again, we set the data
  vector at the point itself, so the $\Delta\chi^2$ is zero by
  construction"), never point at another step or section ("the
  vector of step 2").
- Number every figure and table of a markdown page and refer to them by
  number, never "the figure below". The caption "**Figure 3.**" goes
  below the image and "**Table 2.**" above the table, in the same list
  item or callout as the image or table. Side-by-side images share one
  number; a FIGURES.md heading repeats its guide's number. LaTeX notes,
  notebooks and agent-instruction files are outside this rule.
- Never name a test point by its seed. Name it by the rule that picks it
  or by the parameters that make it a stress point ("the 3×2pt prior-tail
  point with the largest MCMC distance"), listed in a numbered table that
  links to the record holding all its coordinates. Alt text and plot
  titles give this description without table number or seed. Describe a
  sample by what it holds ("draws inside the analysis priors"), not how
  it was redrawn. Seeds stay in commands and file names.
- No ALL-CAPS emphasis in body text ("GENERATED WITH TATT", "the
  DEFAULT settings"); the sentence's contrast carries the stress.
- No commentary about other projects or past incidents ("which in
  other projects exposed interface breakdowns"): state what the
  check does here.
- Avoid transient test measurements in overview prose. Reproducible
  study results belong in the study guide with their settings and saved
  record; published runtimes follow Section 3.0a. Contract tolerances
  and the measurements motivating a numerical default remain documented.
- Preserve default-setting decisions in the relevant test or covariance
  guide and beside the likelihood YAML key: the mechanism, dated evidence
  and reason not to lower the setting. Moving details out of the project
  README must not erase that rationale or create a second copy.

### 3.2 "Adapted from" blocks are adapted, not copied

A block introduced by `[Adapted from <file>]` is adapted from that file: it
shows the reader which lines to look at and what to change, and it does not
have to be a byte-for-byte copy. It may drop lines, add comments, reorder
or elide with `(...)`. It must stay correct about what it teaches:

- key names, file names and the URLs it shows exist and are spelled as in
  the source;
- the line the reader is told to change, and the project's own key and
  pin, show their real meaning (an IGNORE key the reader must comment out
  is shown as it ships);
- when a key is renamed or removed, or a pin moves to another repository,
  update the blocks that show it (`grep -n "KEY_NAME" README.md`).

Other lines in the block are illustration: a change to which projects are
enabled by default, a comment, or a neighboring key does not require a
README edit.

### 3.3 Never present text as images

Code, terminal output, key listings, and data tables are markdown code
blocks or markdown tables — never screenshots. Plots and diagrams may be
images.

### 3.4 Version references: pointers vs boundaries

Two kinds of version mentions exist. Before a release, bump the pointers and
leave the boundaries alone:

- POINTERS (bump every release): `refs/tags/<tag>/` wget URLs,
  `git clone ... --branch <tag>`, the Docker `COCOA_TAG` default and build
  command, sentences of the form "replace the tag `<tag>` in the URL".
- BOUNDARIES (never bump — they are historical facts): sentences like
  "From `v4.11.4` on, the yml files are named `cocoapy311-*`",
  "tags older than `v4.11.4` carry the `cocoapy310` prefix",
  "installed before `v4.11.4`".

After bumping, run `grep -n "v4\." README.md` and justify every remaining
old-version mention as a boundary.

### 3.5 mpirun command conventions

- Read the matching sampler example in the main README before choosing
  MPI counts; do not replace it with a two-rank smoke run. Its documented
  examples use the following ranks:

  | Sampler | Linux | macOS |
  |---|---:|---:|
  | Cobaya MCMC | 4 | 4 |
  | Annealed minimization | 21 | 12 |
  | Annealed profile | 21 | 12 |
  | Nautilus | 90 | 12 |
  | PolyChord | 90 | 12 |

  These are example allocations, not algorithmic requirements. Cobaya
  MCMC runs one chain per rank; minimization, profile and Nautilus pools
  reserve a coordinator. Preserve sampler-specific launch syntax and
  hybrid OpenMP placement rather than copying a different sampler's
  worker layout or the pure-emulator `--map-by slot` blindly.
- All Linux MPI commands: `--mca pml ob1 --mca btl vader,tcp,self`
  (never `^ucx`).
- Commands that can span multiple nodes additionally carry
  `--mca btl_tcp_if_exclude lo,docker0,virbr0,ib0`, the `-x` environment
  forwarding list, and `--mca mpi_yield_when_idle 1`.
- Mapping: OpenMP-heavy commands (plain MCMC, hybrid EMUL2) use
  `--map-by numa:pe=${OMP_NUM_THREADS}`; single-thread emulator (EMUL)
  commands use `--map-by slot`.
- Long commands break after `-n X --oversubscribe \` with
  `--mca pml ob1 --mca btl vader,tcp,self \` on its own continuation line.
  The same line-break style applies to sbatch scripts.
- macOS commands stay bare `mpirun` with no mca flags. Never add the Linux
  flags to macOS commands "for consistency" — the omission is deliberate.
- Project READMEs carry one standard "Running on more than one node"
  note with three items: network interface, environment, Slurm geometry.
  Copy the main README's note without adding transport-version history
  or a collection of external documentation links. Keep the common text
  identical across projects; link to it from repeated launch sections.

### 3.6 Anti-AI prose rules (README, comments, docstrings, commit messages)

These rules apply to every piece of explanatory text: README prose,
Python comments and docstrings, error messages, and commit messages.
The target reader is a physics student who knows no AI-agent language
and may know little Git.

- **Describe the current state, never the editing history.** When a rule
  changes, rewrite the explanation in place. Never write "now", "new
  rule", "previously", "as of", a date attached to a rule, or a
  reference to the request/review that caused the change. Git holds the
  history.
- **Abstractions need real examples.** A broad term (test, key, block,
  freeze) gets one or two concrete repository examples nearby: a real
  file or command, the action, and the visible result.
- **Define terms where first used, keep one name per object.** Never
  rotate synonyms (script/tool/utility for the same file); never write
  "X (called Y in the code)" before the difference is explained.
- **Prefer naming the thing to pointing at it.** If a reader could ask
  "which one?", write the noun instead of a stand-alone "this", "that"
  or "In this case": "When users skip the syren-Halofit correction, the
  overhead is…". "This" and "that" read well when only one thing fits:
  the page, project or function the text belongs to, the code a comment
  sits on, or a noun just named.
- **When cutting text, keep every number, condition and tradeoff.**
- **Sentences follow the ASD-STE100 structure rules, not its
  dictionary.** Keep exact physics, numerical and code terms.
  - One idea per sentence: split a sentence that joins two facts, but
    keep the "because" that ties a reason to its result.
  - Soft goal: about 20 words in an instruction or a code comment, 25
    in an explanation. Commands, paths and equations do not count.
  - Write instructions in the imperative: "Run the scan", not "The scan
    should be run".
  - The anti-AI rules below take precedence: a run of short,
    same-shaped sentences is worse than one clear long sentence.

Before writing or reviewing any prose, read
`references/anti_ai_vocabulary.md` and check every changed passage against
it: the banned and decorative words and phrases, generic praise, and the
sentence- and paragraph-level patterns (the em dash among them).

### 3.7 Verification after every README edit

Run all that apply and report the results:

1. Render check (markdown-it, commonmark preset with tables enabled):
   the file must render; tables produce `<table>`, notes produce
   `<blockquote>`; count them if the edit touched one.
2. Adapted blocks: every `[Adapted from ...]` block touched by the change
   is still correct about what it teaches (Section 3.2).
3. Link/anchor check: every `#anchor` used in the TOC or cross-references
   has a matching `<a name="anchor">`, and no link points into another
   repository of the group (Section 3.0a): no group `github.com` URL
   outside a clone or download command, and no relative path that leaves
   the repository.
4. URL check (after tags exist on GitHub):
   `curl -s -o /dev/null -w "%{http_code}" <raw URL>` must print 200.
5. GitHub alert blocks use `> [!NOTE]`, `> [!TIP]`, `> [!Warning]` syntax.
6. For a shared correction, inspect all project counterparts. Verify
   rendered tables, code blocks, links and anchors before reporting it
   complete. Documentation or path-only changes do not require rerunning
   numerical studies; preserve saved results and update their readers.
7. Figure and table numbers run 1, 2, 3 with no gaps. Every "Figure N"
   or "Table N" points to an existing caption, unless it cites a paper.
   After renumbering a page, find the references to it on other pages:
   `command grep -rnE --include='*.md' '(Figure|Table)s? [0-9]+' README.md Cocoa/projects`

### 3.8 LaTeX notes: check every build (every project)

Every project, with or without its own skill, checks a note's build before
installing its PDF (`notes/<note>/`):
- The log has no errors and no undefined references or citations, and
  it reports `Output written on <note>.pdf (N pages ...)`.
- The PDF text has no `??`. This command prints nothing:
  `gs -q -dNOPAUSE -dBATCH -sDEVICE=txtwrite -o - <note>.pdf | grep -n '??'`
  (`pdftotext <note>.pdf -` works too where poppler is installed).
- Render every page and look at them:
  `gs -q -dNOPAUSE -dBATCH -sDEVICE=png16m -r60 -o page-%03d.png <note>.pdf`.
  No page holds only a figure and white space, and each float sits near
  its first reference.
- The file starts with `%PDF` and ends with `%%EOF`; a build cut short
  leaves a truncated PDF.

## 4. Release checklist

Before a Cocoa tag is created, verify in `set_installation_options.sh`:

1. Debug/dev keys commented: `COCOA_OUTPUT_VERBOSE`, `COCOA_OUTPUT_DEBUG`,
   `COSMOLIKE_DEBUG_MODE`, `SWITCH_TO_DEV_MODE`.
2. Every dependency pinned (no repository cloning a floating branch); each
   pinned tag verified to exist with `git ls-remote --tags`.
3. Project tags point at the versions containing this release's features.
4. README pointer versions bumped (Section 3.4); adapted blocks still
   correct (Section 3.2); Docker `COCOA_TAG` default matches.
5. After the tag is pushed: the `refs/tags/<tag>/cocoapy311-linux.yml` raw
   URL returns 200.
6. Whenever the organization or repository of Cocoa, the core or a
   project changes, every agent working on it (Claude, Sol or another)
   reviews every README (the main README, each project's README.md, tests/,
   covariance/, data/ and notes READMEs) so each one names the organization
   and repository the code lives in. This covers development code merged
   from SBU-COSMOLIKE into the CosmoLike organization for a release, a move
   between organizations, and a fork of Cocoa or of a project that ships its
   own pins (forks are allowed and exist; a fork's READMEs name the fork):
   - each `[Adapted from Cocoa/set_installation_options.sh]` block shows
     the new repository URL and pin (a release tag instead of a development
     branch where that applies);
   - prose that names an organization, repository URL, branch or tag
     ("The shipped file pins each project to a branch.") follows the same
     change;
   - grep all READMEs for the previous organization, repository names and
     branch (today `SBU-COSMOLIKE`, `CosmoLike`, `lowrank_fftlog`); each
     remaining hit is justified or fixed. A link into another repository
     is replaced by words (Section 3.0a).

## 5. Known traps (each of these happened; do not repeat them)

- Compiler symlink names: the conda-forge triplet is
  `x86_64-conda-linux-gnu-*`. The old `x86_64-conda_cos6-linux-gnu-*` names
  are retired; any instruction using them creates dangling symlinks.
- Filenames referencing another project (for example a `filename_baryon_pca`
  pointing at a different project's chains folder) survive copy-based project
  creation; grep for the source project's name after any copy.
- Tags must share the `v` prefix style; a tag named `4.X.Y` (no `v`) will be
  missed by `v*` globs in scripts and searches.
- macOS arm compile failure — mpicxx dies with
  `arm64-apple-darwin20.0.0-clang++: No such file or directory`: conda-forge
  `cxx-compiler` 2.0.0 dropped the `clangxx_osx-arm64` triplet shim that
  the MPI compiler wrappers expect. Fix: pin `c-compiler`, `cxx-compiler`,
  and `fortran-compiler` to 1.11.0 in the `cocoapy311-osxarm*.yml` files.
  Version fixes go into the base/loose ymls AND the lock file is regenerated
  with conda-lock (`-p osx-arm64`); never hand-edit a lock file.
- Key-name mismatch between options file and script: if
  `set_installation_options.sh` exports `XXX_THEORY_URL` but the setup
  script reads `${XXX_URL:-<default>}`, the default URL silently wins, and
  a pinned commit that exists only in the intended fork fails later with
  `fatal: unable to read tree <commit>`. When touching a pin trio, grep the
  consuming script for the exact key names it actually reads.
- Emulators fail silently outside their training box: out-of-range inputs
  (for example baccoemu with `omega_baryon` below its box) return -inf/NaN
  with no exception. The theory block must validate the box and reject the
  point (`references/theory_block_integration.md`, step 8).
- A guard copied from the neighboring block: the bfmt symlink blocks in
  `start_cocoa.sh`/`stop_cocoa.sh` shipped guarded by `IGNORE_FASTPT_CODE`,
  copy-pasted from the FAST-PT block above them. After copying any guarded
  block, grep the new block for the donor's key.
- `~/.condarc` edits: steps that temporarily change conda channel settings
  (the channel allowlist) must save a copy first and restore the file
  byte-for-byte afterwards (verify with `diff`) — never reconstruct it from
  memory.
- Validating cobaya yamls: they may contain the `!defaults` tag, which
  plain `yaml.safe_load` rejects. Use cobaya's own loader (or register a
  tolerant constructor) when checking that a yaml parses.
- Notebooks lag interface upgrades: the EXAMPLE_EVALUATE notebooks call the
  compiled cosmolike bindings directly (their own CAMB run, `set_cosmology`,
  `compute_data_vector_masked`), a path the cobaya pipeline never exercises.
  After any binding change (`init_IA` growing `ia_code`) or C-side
  validation change, sweep every project's `*.ipynb` for the old call and
  run the project's `tests/test_notebook_interface.py`, which rebuilds the
  notebook call sequence against the frozen data.
- Cosmolike grid validation aborts the process, not the call: a
  non-monotone grid handed to `set_cosmology` hits `log_fatal` + `exit`
  in basics.c, a dead Jupyter kernel with no traceback. Reproduce
  notebook crashes headlessly (the cells as a script in a subprocess)
  before guessing. Interior linspace segments take `endpoint=False`.
- Notebook wrapper defaults mirror the project's yaml, not each other:
  before homogenizing a signature default across projects, check that
  project's `EXAMPLE_EVALUATE*.yaml`. Structure (fold formulas, follower
  laws such as `init_ntable_lmax(int(<yaml lmax> + 20000*(CLAccuracyBoost-1)))`)
  is unified across projects; values follow each numbered EVALUATE yaml.
  The notebook's fiducial cell mirrors the yaml's sampler.evaluate
  override block, never the ref distributions' locations (roman
  EVALUATE2: chi2 0.07 at the override point, 20480 at the ref locations).
- Notebook compute functions must reset the interface state they run
  under: every def that drives the compiled interface (data vectors,
  derivatives, response functions, the Fisher dv) calls
  `init_ntable_lmax` with the project's unified law AND
  `init_accuracy_boost` (plus `init_binning` for real-space outputs)
  itself, never inheriting them from an earlier cell. Audit every code
  cell containing both `def ` and `ci.` for both init calls and the law
  string. Prove a fix with a pollute-then-repeat run: a foreign
  lmax/boost/binning set between two identical calls must leave the
  outputs bit-identical.
- Check for an MCMC-optimized entry point before wiring an external
  library, and use it; this is a requirement. Scan the public API for
  factory, evaluator, or precompute interfaces (`build_*`, `*Evaluator`,
  cached constructors; pyspk's `build_sup_model_evaluator` costs 0.065
  ms/call against 0.42 for `sup_model`). Without such a split, first copy
  the relevant internals into the theory block, so setup runs once in
  initialize(); only when copying does not work, patch the library
  through `cocoa_installation_libraries/<name>_changes`, because a patch
  is carried forever. Prove the outputs bit-identical against the plain
  call, and record the measured per-call cost in the commit message.
- Check-label families must not collide with physics parameter names
  (feedback checks B1-B7 read as the galaxy bias b2; they are BF1-BF7).
  Before coining a label family, grep the parameter namespace (b_n, A_n,
  M_n, DZ_n). In chat and commit prose, name the check with its family
  ("check BF2, the SP(k) Akino relation"), never a bare letter-digit
  token.

### 5.1 Creating a new accuracy or unit check (the chi2 = 0 doctrine)

The doctrine governs every check that compares two computations (two
implementations, two accuracy settings, two code versions) at any
evaluation point, not only accuracy checks against stored vectors.

- Each test's docstring names the realistic bug that makes it fail (a
  wrong cache reset, a missing provider, a wrong setting). An assertion
  that can fail only on a crash or a NaN is a smoke check: label it so,
  and pair it with a comparison that a wrong number would fail.
- Before writing an assertion on any chi2-derived quantity, name the
  Taylor order it measures. Away from its minimum a chi2 responds
  linearly (2 r^T C^-1 delta: the residual to the loaded data times
  the vector difference), so a chi2 difference between two
  computations measures their distance from the data, amplified by
  wherever the point sits, never the disagreement under test.
- The correct form makes one computation's data vector the fiducial
  of that point, so its own chi2 against it is zero by construction,
  and reports the other computation's chi2 against that vector: the
  quadratic delta^T C^-1 delta, computed from the two printed
  .modelvector files and the masked inverse covariance, or through a
  temporary dataset descriptor naming the generated vector (the TATT
  pattern). A per-point sweep generates one fiducial vector per
  point. Example: a baryonic-feedback accuracy check generates the
  feedback-on vector at the fiducial and compares against it; the
  same check against the feedback-free stored vector sits at
  chi2 ~ 229 and measures the slope of the mismatch, not the
  numerics.
- The check's configuration must be fully measurable. The fiducial
  point sits inside every component's validity or training box
  (shift a parameter and record why: BACCOemu's omega_baryon floor
  at 0.04001 sits exactly above an omegab = 0.04 fiducial), and the
  method's parameters keep the model inside its calibrated band over
  the full evaluation grid: a configuration that triggers fallbacks
  tests the fallback, not the method. Scan for NaN/fallback log
  lines across the grid before freezing a parameter point.
- Rejections belong to samplers, never to checks. A check that
  reports "the point was rejected" as its result is a failed check
  design; reconfigure until the quantity is measurable.
- Ship the one-knob-at-a-time scan alongside the all-knobs
  comparison (the K-scan pattern), so a large delta names the knob
  that causes it.
- New frozen files enter the SHA-256 manifest through the generator,
  never by hand.
- Raw chi2 values against the shipped data may still be printed,
  labeled as information, never asserted on.

### 5.2 The frozen-test machinery of the cosmolike projects

Every cosmolike project carries the same test technology under
`projects/<name>/tests/`, and a maintenance task that touches data
vectors, likelihood defaults, or reference values must work through
it, never around it. `frozen/` holds the frozen state; its only writer
is `generate_frozen_reference.py`, and `manifest_sha256.json` pins every
file in it, so nothing under `frozen/` is edited by hand. A refreeze
runs only with the maintainer's authorization.

The frozen configurations pin every option that existed at freeze
time, and nothing else. A
likelihood yaml key added later resolves from the LIVE defaults when
a frozen model is built, so a new key (or a changed default) changes
what the frozen tests evaluate without touching a byte of `frozen/`.
This is the one place where a saved configuration takes today's default
(the rule of Section 8.7 holds everywhere else): after adding a likelihood
key or changing a class-yaml default, refreeze, or show that the frozen
references do not move.

Before a refreeze, or a change to a frozen example, its generator or the
setting-sequence tests, read `references/project_tests.md`, Section 1.
New checks follow the chi2 = 0 doctrine of Section 5.1.

## 6. Bash style guide (observed across all installation_scripts)

When writing or editing a script, imitate these conventions exactly. They
hold across the ~85 scripts in `installation_scripts/`.

### 6.1 Layout

- `#!/bin/bash` first line (even though scripts are sourced).
- Sections separated by full-width divider comments:

      # ------------------------------------------------------------------------------
      # SECTION TITLE IN WORDS ------------------------------------------------------
      # ------------------------------------------------------------------------------

- Order inside a script: the skeleton of Section 2.2.

### 6.2 Naming

- Environmental keys and script-level variables: UPPER_SNAKE
  (`PACKDIR`, `ECODEF`, `CCIL`, `PLIB`, `URL`, `FOLDER`, `TMP`, `TMP2`).
- `PRINTNAME` holds the banner text passed to `ptop`/`pbottom`.
- Functions: lowercase (`cdfolder`, `cpfolder`, `cpfile`, `gitact0`,
  `wgetact`, `devurl`, `error`, `unset_all`).
- Abbreviation comments are welcome where a name is dense:
  `# E = EXTERNAL, CODE, F=FOLDER`.

### 6.3 Quoting and parameter expansion

- Must-exist expansion everywhere a wrong value would be destructive:
  `"${VAR:?}"`. Every `rm` path uses it (Section 2.4).
- Defaults with fallback: `"${XXX_URL:-"https://github.com/..."}"`.
- Optional test: `[ -n "${KEY:-}" ]` / `[ -z "${KEY:-}" ]` — always with
  the `:-`, so the test still works in a user's shell with `set -u` on.
- Case conversion: precompute the case variants with `tr` once at the
  top (golden rule 17); `projects/copy_and_rename_project.sh` is the model.

### 6.4 Output and error text

- Commands are silenced by appending `>>${OUT1:?} 2>>${OUT2:?}`; OUT1/OUT2
  are chosen by the verbosity keys, so never hardcode `/dev/null`.
- User-visible progress uses `ptop "DOING X"` / `pbottom "DOING X"` pairs
  with identical text.
- Error messages come from the `EC<N>` catalog exported in
  `flags_derived.sh` (for example `EC15="GIT CLONE"`,
  `EC34="SYMLINK CREATION FAILED"`). To add a new error string, add the next
  `EC<N>` there and reference it as `"${EC<N>:?}"`; do not inline new
  free-text messages in scripts when a code fits.
- No `set -e` in scripts: every command's failure is handled explicitly with
  `|| { ...; return 1; }`. (`COCOA_OUTPUT_DEBUG=1` makes setup_cocoa.sh and
  compile_cocoa.sh run each listed script under `set -exo pipefail`;
  scripts must still work without it.)

### 6.5 Idempotence patterns (scripts run twice safely)

- Clone guard: `if [ ! -d "${PACKDIR:?}" ]; then git clone ...; fi`,
  preceded by `if [ -n "${OVERWRITE_EXISTING_XXX_CODE:-}" ]; then rm -rf ...`.
- Symlink guard: `if [[ ! -L "${LINK}" ]]; then ln -s ...; fi` on create,
  `if [[ -L "${LINK}" ]]; then rm -f ...; fi` on remove.
- Expensive pip stages use a sentinel file whose name contains a hash of the
  inputs (see `PIPCP_HASH` in `setup_pip_core_packages.sh`); changing the
  inputs invalidates the sentinel automatically.
- Cleanup `rm` lines append `2>/dev/null` so missing files are not errors.

### 6.6 Loops, arrays, platform

- Arrays: `declare -a NAME=("item1"` ... one item per line ... `)`.
  Script lists in `setup_cocoa.sh`/`compile_cocoa.sh` follow this form.
- Index loops are C-style: `for (( i=0; i<${#TMP[@]}; i++ ))`; use
  glob loops (`for f in ...`) when no index is needed.
- Platform switches: `case "$(uname -s)" in Linux) ... ;; Darwin) ... ;; esac`.
  Linux and macOS variants stay as separate explicit blocks — do not merge
  them with clever conditionals.
- `sed` is GNU sed from the conda environment:
  `sed --in-place --regexp-extended 's@old@new@g'` (note `@` delimiters when
  paths contain `/`).

### 6.7 Didactical comments carry worked examples

Cocoa's scripts are read by students. When a line uses advanced bash —
`find -print0`, `IFS= read -r -d ''`, `${f//old/new}`, `:?` guards,
`cmd || action` — the comment explains each flag or expansion in place,
and then SHOWS the line at work with one small concrete example: real
names from the repository, input and output side by side. The model is
`rename_tree()` in `projects/copy_and_rename_project.sh`:

    # Example: with ${2} = lsst_y1, run inside the copied data folder,
    # the output is one stream of \0-separated relative names:
    #     ./lsst_y1_cov\0./lsst_y1_source.nz\0...

    # Example: f = ./lsst_y1_cov    g = ./xxx_cov        -> mv runs
    #          f = ./LSST_Y1_notes  g = ./LSST_Y1_notes  -> skipped

Rules for these examples:

- Use names that actually exist in the repository, so a student can run
  the fragment and see the same output.
- When a guard or branch exists, show both sides (the case that acts
  and the case that is skipped), as the mv example above does.
- Explanations and examples state what the code does today and the
  invariant it satisfies, never its history (Section 8.6); decision records
  live in commit messages and the backlog, not in source comments.

## 7. Integrating an external code as a Cobaya theory block (the bfmt case)

Before adding a theory block, or an external emulator or model code that a
theory block imports, read `references/theory_block_integration.md`: the
eight-step checklist in build order, with the bfmt (baryonic feedback) block
as the worked example. A theory block rejects a point by returning `False`
from `calculate()`, never by raising `LoggedError`.

## 8. Python scripts: style and documentation contract

This contract applies to every Python file committed to a Cocoa
repository: tests, maintenance
scripts, generators, drivers. The intended reader is a physics student
who understands C-like control flow but may not know advanced Python
idioms.

### 8.1 Code shape

- Explicit, C-like control flow. One consequential operation per line.
  An `if` block over a clever expression; an explicit loop over a
  comprehension whenever the loop validates, mutates, logs, or does
  more than one transformation.
- Stage operations into named intermediate variables. NO-GO:

      training = torch.from_numpy(rows[idx].astype("float32")).to(dev)

  GO (each step can fail on its own line and be named in an error):

      training_rows = rows[idx].astype("float32")
      training = torch.from_numpy(training_rows)
      training = training.to(device=dev)

- Use named (keyword) arguments whenever the callee accepts names.
- Function signatures with two or more arguments put one argument per
  line, each with a short comment on the same line (meaning, unit or
  shape), as in C:

      def xi(
          ntheta=None,            # number of angular bins
          theta_min_arcmin=None,  # smallest bin edge [arcmin]
          omegam=omegam,          # total matter density today
      ):
- Calls follow the same style: a call with three or more arguments, or
  one that does not fit on a line, puts one argument per line and the
  closing parenthesis on its own line; a tuple unpacking with three or
  more targets puts one target per line. Packed multi-line calls such as

      _set_state(omegam=omegam, omegab=omegab, H0=H0, ns=ns,
                 w=w, w0pwa=w0pwa, AccuracyBoost=AccuracyBoost, ...)

  are not used on cold paths.
- Comparisons with a literal constant put the constant first, as the C
  code does (`if 1 == limber:`, `elif 0 == IA_model:`). Identity tests
  stay `x is None`; membership stays `x in (...)`.
- Cold-path Python reads like the C code it calls: explicit for loops,
  one operation per line, the layouts above. A reader who knows the C
  side must recognize the same shapes in the Python.
- A dictionary or list with three or more entries puts one item per
  line.
- Forbidden when a plainer form exists: the walrus operator `:=`,
  nested comprehensions, chained ternaries, a `lambda` where a named
  function is clearer, starred unpacking that hides value order, and
  monkey patching (replacing a function/method/module attribute at
  run time) anywhere, including tests.
- Never de-vectorize a numerical hot path for readability: vectorized
  numpy stays vectorized, with a comment giving the mathematical
  reason or shape invariant instead.
- Validate inputs BEFORE any mutation, file write, or expensive setup.
  A failure message states: what failed, the observed value, the
  required condition, and the corrective action. "invalid input" is
  never enough. No silent fallback, no silent coercion.
- Keep lines within 90 columns; prefer parentheses over backslash
  continuation; match the indentation style of the file being edited.

### 8.2 Documentation density (the activations.py standard)

Roughly half of every file is explanation, written for someone who
knows the physics but not this code. This example shows the expected
density; imitate its shape (a constant with the meaning of its value,
a docstring teaching the mechanism and the reason, an Arguments block
in `name = description` form, and inline comments that state
invariants rather than narrate lines):

```python
# The race tests must run multi-threaded: with one thread there is no
# thread scheduling, so an OpenMP race could never show up.
REQUIRED_OMP_THREADS = "4"


def verify_frozen():
    """Fail every test up front when the frozen state was edited.

    Compares the stored manifest with a fresh hash of tests/frozen/ in
    both directions, so an edited file (CHANGED), a deleted file
    (MISSING), and a new file (EXTRA) are all reported. This runs
    before any model is built: a tampered frozen state must not
    produce a plausible-looking chi2.

    Returns:
      nothing when every frozen file matches the manifest.

    Raises:
      AssertionError listing every mismatched path and pointing to
      generate_frozen_reference.py --overwrite for a deliberate
      refresh.
    """
    # expected = the {relative path: sha256 digest} table written at
    # freeze time; it is the definition of "untouched"
    with open(MANIFEST_FILE) as f:
        expected = json.load(f)["files"]
    # actual = the same table computed from the files on disk right
    # now (compute_manifest walks frozen/ and fingerprints each file
    # with SHA-256, skipping only python bytecode caches)
    actual = compute_manifest()
    # collect every discrepancy before raising: a report naming all
    # problem files at once beats failing on the first one
    problems = []
    for rel, digest in expected.items():
        if rel not in actual:
            # the manifest lists it but the file is gone from disk
            problems.append(f"MISSING  {rel}")
        elif actual[rel] != digest:
            # the file exists but at least one byte differs
            problems.append(f"CHANGED  {rel}")
    # both directions matter: a file ADDED to frozen/ is as suspicious
    # as an edited one, so the reverse scan runs too
    for rel in actual:
        if rel not in expected:
            problems.append(f"EXTRA    {rel}")
    if problems:
        raise AssertionError(
            "Frozen test data does not match the manifest:\n  "
            + "\n  ".join(problems))
```

At a call site, say what the called helper produces, not just its
name: the reader should not need to open another file to follow the
flow.

Concretely:

- **Module docstring** teaches the domain first: what the file
  computes, the definition of every non-obvious term it relies on
  (assume the reader has NOT seen the framework before), how the
  pieces relate, and how to run it when it is runnable.
- **Every function, method, and class gets a docstring** with:
  - a first sentence containing a subject and a verb;
  - a paragraph explaining the mechanism and WHY it is built this way
    (the non-obvious decision, the failure it prevents);
  - an `Arguments:` block naming every parameter as
    `name = what it is, units/shape/valid range when relevant`. Its
    layout (aligned `=` signs, groups by role, defaults last) is
    written in Section 7 (Docstrings) of the Cosmolike skill's
    python.md (path in 8.8), with an example;
  - a `Returns:` block (type, shape, units);
  - a `Raises:` block when the function refuses inputs;
  - side effects (files written, directories changed, state mutated).
- **Comments state reasons, invariants, units, and failure
  boundaries — never the next line.** NO-GO: `# add one to counter`.
  GO: `# count accepted rows only; rejected rows must not shift
  checkpoint indices`.
- **Comments teach; jargon without its lesson is banned.** A comment
  must not lean on project-internal vocabulary — drift, descriptor,
  frozen, fiducial, coverage — unless that comment (or the docstring
  it sits under) spells the concept out in plain words at the point
  of use. Write for a physics student opening the file for the first
  time. Calibrate "knows python" carefully: assume BASIC working
  knowledge with gaps, the way a C programmer reads python — they
  will not remember what an idiom does on the fly, and the comments
  must save them the trip to the python documentation. Whenever a
  line uses a non-obvious python construct (splitlines with
  keepends, a comprehension with a condition, a generator expression
  inside sum, functools.partial, a with-statement's cleanup
  guarantee, star-unpacking, str.format field syntax), the comment
  at that line says in plain words what the construct produces.
  Prefer the plainer construct when it reads better in C terms: an
  explicit loop that a comment can narrate beats a nested one-liner
  that needs a paragraph.
  Example: "the same drift condition build_point checks" names
  neither the condition nor what drifts; say instead that the drawn
  point and today's model must name the same sampled parameters.
  Likewise "the new descriptor is the frozen descriptor text with only
  its data_file line replaced" assumes the reader knows a descriptor; say
  instead: the ".dataset" file, the small text file listing which data
  files the likelihood reads, one `key = filename` line each, rewritten
  with one line changed.
  Repeating a lesson where the concept reappears beats defining it
  once far away.
- **Every constant** carries a comment with the meaning of the chosen
  value (why 0.2, why 4 threads, why this list of nine cosmologies).
- **Blocked vocabulary**, in ALL documentation (READMEs, C/C++
  comments, Python docstrings): "accessor". Say what the function
  does instead - the lookup function, the table read - or name the
  function itself. The list grows as the maintainer flags words;
  check it before reaching for computer-science jargon.
- Python prose follows the anti-AI rules of Section 3.6 in full.

### 8.3 Scope discipline

- A narrow bug gets a narrow fix: no new registry, framework, or
  validation subsystem where a short direct check repairs the named
  problem ("Do not overengineer" above).
- Do not turn one task into a repository-wide cleanup; note other
  problem sites and report them instead.
- Tests may be longer than the code they test (they show valid and
  invalid cases), but they follow every rule above, including full
  docstrings.
- As a guide, a fix for one bug that adds plus deletes more than about
  4000 characters outside the tests needs a stated reason why the
  smaller direct repair is unsafe, or it is split.
- Add a protective check when it is simple, cheap, and sits where the
  value enters. Do not build a framework to anticipate every way a user
  could express an equivalent scientific choice: document the limit and
  leave the choice with the user. A best-effort check says what it
  actually compares; it never claims to be a proof.
- A bounded repair may leave a harmless exceptional case uncovered. Say
  so exactly; do not claim complete coverage.

### 8.4 Cold paths and hot paths

Mark every changed path before writing.

- A **cold path** runs once or rarely: configuration, validation,
  set-up, file handling, command parsing, reporting, object
  construction, figure layout. Every rule of 8.1 applies in full.
- A **hot path** repeats many times or works on whole arrays: a
  vectorized numpy kernel, the per-evaluation body of a likelihood, a
  loop over thousands of table nodes. Dense numerical syntax is allowed
  there only where it is needed for speed or states the mathematics
  more directly, and it still needs descriptive names at the inputs and
  outputs, a comment with the mathematical reason or shape invariant,
  the shapes and units in the docstring, a timing before and after when
  the execution shape changes, and a regression check of the numbers.
- The set-up, validation and error handling around a hot kernel are
  cold paths.

### 8.5 No monkey patches

A monkey patch replaces existing executable behavior while Python is
running: replacing an imported function or a method, changing
`sys.modules`, `__defaults__`, `__code__` or `__class__`, and using
`patch`, `patch.object`, `patch.dict` or pytest's `monkeypatch`
fixture. New ones are prohibited everywhere, tests included. Use
instead:

- an explicit argument that receives the replacement;
- a subclass defined before use;
- a temporary file or directory;
- a separate process whose files, arguments or environment are chosen
  before Python imports the code (the worker-subprocess pattern of
  `shared_test_units/`).

Importing a module or binding an alias is not a monkey patch; replacing
behavior through that alias is. Replacing a method on even one local
instance is one. An existing monkey patch met during other work is
reported, not fixed in passing.

### 8.6 Explain the current code, not its history

Comments, docstrings, command help and error text say what the code
does now and why. They do not record the requests or reviews that led
to it.

- When behavior changes, replace the old explanation in place: no
  dated correction, no "now does X", no review round, no ticket number,
  no model name.
- No person's name, no personal pronouns, no attributed quotations.
- Audience nouns: **the user** (who runs or configures the code) and
  **the reader** (who reads the code or its documentation).
- A date stays when the program reads or computes it, or when it
  identifies a data release or a publication. "previous", "history"
  and "phase" stay when they name run-time data or an algorithm step.

NO-GO: `# Rule from the latest review: now refuse a dirty worktree.`
GO: `# Refuse a dirty worktree so uncommitted files cannot enter the
release.`

### 8.7 Interfaces, saved files and dependency versions

- Return shapes, the order of a returned tuple, and units are part of
  the interface. Changing one is an interface change: every caller
  (each project's wrappers, notebooks and tests) changes in the same
  piece of work.
- Document unavoidable positional conventions near the call or in the
  docstring: plotting coordinates, `einsum` operands, the tuple a
  wrapper returns.
- A value saved to a file for later use (a frozen test configuration, a
  chain header, a cached array) is saved fully resolved, including the
  defaults the code applied. A reader of that file never substitutes
  today's code default for a missing key: it names the key and stops.
- Do not add compatibility branches for a dependency version outside
  the declared Cocoa environment (the conda yml files). Detect the
  unsupported version at the first shared boundary and stop with one
  clear error.

### 8.8 Plotting functions and notebooks

A notebook writes its numerical settings (accuracy boosts, integration
levels, lmax, nonlinear model, CAMB extra_args, Fisher stencil settings) in
its own cells, as literals with a comment. It never reads them from an
example yaml: a yaml edit must not silently change, or break, a notebook.
A Fisher cell uses the project's converged Fisher setting (golden rule 2),
never the MCMC settings of the example.

Figure style lives in one place: the `figures` skill
(`.claude/skills/figures/SKILL.md`). It fixes the house rcParams
block, the colorblind-safe palette with redundant encodings, legends
and labels kept off the data by a check in code, the layouts per
medium (papers and notes, notebooks, READMEs and studies), captions
and the plot-folder contract. Read it before writing or changing any
figure, plotting script or notebook plotting cell; do not copy its
blocks into this skill or into a project.

The data-vector plotting functions and the notebook helpers live in
the Cosmolike core (`cosmolike_notebook_utils/`), and their coding
conventions (signature order, the `*_ref` ratio mode, `show = None`,
malformed-input behavior, the rule that the module never imports a
project's compiled interface) are written in the Cosmolike skill:
`external_modules/code/cosmolike_core/.claude/skills/cosmolike-dev/references/python.md`,
Section 10. Read it before writing or changing a plotting function, a
notebook wrapper or a notebook; the figures skill's plotting-code
section points there too.

### 8.9 What to report with a Python change

- the changed `path::symbol` list, each marked cold or hot;
- the tests and checks that were run: exact commands, return codes and
  the important output lines;
- for a hot path: the timing before and after and the numerical
  regression result;
- for a plotting function: which modes were rendered and looked at;
- what was not run or not verified, stated plainly;
- other problem sites noticed and left alone.

A checkbox without a command or an inspected result is not evidence.

## 9. Interpreting the project accuracy tests

The A1–A6 knob scans report advisory measurements. Select ordinary accuracy
at representative joint cosmology and nuisance points using golden rule 1.
Report the broad-prior stress results separately. For the metric, point
selection and postprocessing checks, read
[Interpreting the project accuracy tests](references/project_tests.md#2-interpreting-the-project-accuracy-tests). A fix inside
`external_modules/code/cosmolike_core` follows the cosmolike-dev skill
(`external_modules/code/cosmolike_core/.claude/skills/cosmolike-dev/`).
Before comparing two codes (CosmoLike against another code, C against
Python), adding a numerical runtime option that every likelihood yaml and
notebook wrapper must declare, or timing cache-keyed code, read that
skill's `references/general_lessons.md`.

## 10. The execution backlog (cocoa_installation_libraries/notes/backlog.md)

The backlog is the execution tracker: one `- OPEN` index line per
unfinished ticket, one anchored section per ticket, and a Closed
archive that works as a compressed decision record (dated
measurements are kept there on purpose).

- **Close the ticket in the same session that finishes the work.**
  "Implemented and validated" means closed: remove the `- OPEN`
  index line and the ticket section, and add a compressed entry to
  the Closed archive keeping the dated measurements and decisions.
  Do not leave a ticket open because maintainer-only steps remain
  (commits, pushes, merges, a deferred default flip): those are
  recorded as deferred decisions inside the closed entry, not
  reasons to stay open.
- New work agreed in conversation gets a ticket before or while it
  is done, following the existing section template (High-level
  summary / Current status / What is already in place / What is
  missing / Technical record).
- After any backlog edit, verify the file's own invariant: the
  number of `- OPEN` index lines equals the number of
  `<a id="open-...">` anchors, and every index link resolves.
