---
name: example-dev
description: >-
  Use for any work in Cocoa/projects/example: likelihoods, yamls, notebooks,
  tests, scripts, READMEs, emulators and FoM checks. Cocoa's non-Cosmolike
  example yamls: CMB, supernovae, BAO and CMB-lensing runs.
---

# Example (example)

The example yamls used throughout Cocoa's
[main README](../../../../../../README.md), which also gives the `mpirun`
commands to run them. Each yaml combines external likelihoods (Planck, ACT,
SPT, SO-simulated CMB; Pantheon, Pantheon+, DES-Y5 and Roman supernovae; DESI
and SDSS BAO; ACT DR6 lensing) with a theory code: CAMB, CLASS or `EMUL`
(Cocoa's neural-network emulators, including one CosmoPower variant). The
project's [README](../../../README.md) tabulates every example with its
datasets and theory.

## Files an agent needs

- EXAMPLE families at the project root: `EXAMPLE_EVALUATE1-11`,
  `EXAMPLE_MCMC1-2`, `EXAMPLE_POLY1`, `EXAMPLE_POST1`, the CAMB drivers
  `EXAMPLE_MINIMIZE1.py` and `EXAMPLE_PROFILE1.py`, and the `EXAMPLE_EMUL_*`
  family (evaluate, MCMC, poly, nautilus, emcee, minimize, profile, scan,
  tension metrics). The emulator sampler scripts are documented in the main
  README; the CAMB drivers in their own module docstrings.
- scripts/: the sbatch drivers for the MCMC, minimize, poly, profile and
  tension-metric examples, plus `EXAMPLE_MIN_COMPARE_CONV.py` (convergence of
  a minimum with its budget).
- data/: the inputs the examples read.

## Differences from lsst_y1, with their reasons

- No likelihood/, interface/, tests/ or covariance/ folders: this project
  ships no Cosmolike likelihood. It exercises Cocoa's external likelihoods
  and samplers, so the Cosmolike project layout does not apply (README).
- No `EXAMPLE_EMUL2_*` examples here: the hybrid examples live in the
  Cosmolike project READMEs, e.g. `projects/lsst_y1` and `projects/des_y3`
  (README).

## Shared guidance

- Emulator accuracy and cheap FoM tests follow Cocoa's
  [emulator accuracy and cheap FoM guidance](../../../../../../.claude/skills/cocoa-maintenance/SKILL.md#emulator-accuracy-and-cheap-fom-tests-keep-their-purposes-separate);
  the benchmark and FoM recipes live only there.
- For ordinary MCMC, evaluate, Nautilus, minimization and profiles, save
  25 focused and 25 broad draws per configuration. Vary cosmology and nuisance
  parameters together, reuse fixed-seed points and keep known failures as
  separate checks. Prefer these samples to a sample of a check's own:
  points far from the fiducial usually belong to the N-models check.
  Use posterior or Fisher draws for the focus. Keep every
  point, focused or broad, inside the emulator-friendly region (Cocoa
  maintenance skill, section "The emulator-friendly region for tests").
  Require $\Delta\chi^2<0.2$ there with the full retained covariance. Broad
  misses guide postprocessing. Broad-prior failures, however many, do not by
  themselves justify higher ordinary defaults. Select by golden rule 1 of the
  Cocoa maintenance skill (fixed scripted order, local controls first, 10%
  rule on committed times); timings taken during a run never select.
  Timings are descriptive across machines; apply YAML changes explicitly.
  Start the Fisher screen at those ordinary controls with the same cap and
  both early exits disabled. Use a short global High/Higher/Highest ladder
  and the approximate FoM from selected refined derivatives only.
- Check every change against the
  [golden rules](../../../../../../.claude/skills/cocoa-maintenance/SKILL.md#golden-rules-check-every-change-against-these).
- Before any expensive test run (FoM ladder, Fisher reference, E5, N-models,
  refreeze), check every configuration it reads twice against the current
  standard (golden rule 13): HMCode2020, N_eff 3.046, each example's pinned
  CAMB set,
  MCMC accuracy for route comparisons, Fisher settings only for derivatives.
- C, interface and performance work follows the core
  [cosmolike-dev skill](../../../../../external_modules/code/cosmolike_core/.claude/skills/cosmolike-dev/SKILL.md).

## LaTeX notes: check every build

Before installing a note's PDF (`notes/<note>/`), check the build:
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
