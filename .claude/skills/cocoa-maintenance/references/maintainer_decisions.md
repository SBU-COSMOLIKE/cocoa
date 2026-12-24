# Maintainer decisions

Settled decisions that implementers and reviewers check against. A change
or a review finding that contradicts one goes to the maintainer (SKILL.md,
"Reviews: writing and receiving"). The golden rules at the top of SKILL.md
are decisions too and are not repeated here.

Decisions can change, but not lightly and never silently. Reopening one
usually means hours of work: every project made consistent again, tests,
references and FoM ladders rerun, READMEs and notebooks updated. When a
decision seems to stand in the way of a new development, bring the
maintainer a full analysis:
- the evidence for the change;
- the evidence against it;
- the cost of the change, project by project.
Without that analysis the decision stands. Do not follow it blindly, and
do not work around it.

## Physics and models

- No CMB or Plik comparison in any project. That check lives in the
  emulators_code repository; project READMEs neither describe it nor
  point to it.
- Intrinsic alignment: DES Y3 and DES Y6 use TATT (the official DES
  choice); every other project uses NLA.
- `IA_code` is 0 (the C FAST-PT) everywhere. The Python FAST-PT (1)
  appears only in accuracy tests.
- The sampled amplitude is `As_1e9`; `sigma8` is derived. Nuisance names
  carry the survey prefix (`<SURVEY>_...`), and every EXAMPLE yaml of a
  data project lists every nuisance.
- The baryon PCA amplitude Q1 is sampled in [-6, 20] everywhere; Fisher
  fixes Q1 at 0.
- ΛCDM EMUL2 runs use the w0wa networks at w0 = -1, wa = 0. There is no
  separate ΛCDM training.
- All sampler runs of one example (MCMC, Nautilus, minimizer, profile,
  post-processing) use the same model.
- New core physics enters only through a likelihood yaml key, off by
  default, so every other project stays bitwise unchanged.

## Accuracy settings

- Every project's tests start from one CAMB set, consistent with lsst_y1
  (AccuracyBoost 1.05, k_per_logint 10, kmax 10), in the MCMC and EVALUATE
  examples and the Fisher benchmarks. Golden rule 1 selects each example's
  final set from there; the yaml comment names the selecting test.
  Covariance examples keep their own set.
- The tests decide accuracy defaults by golden rule 1 (fixed scripted
  order, first passing candidate as base, then the gain and 10% rules); the
  maintainer does not pick defaults by hand.
- The broad-prior (N-models) points never force a slower MCMC default. Their
  test reports and plots every failure with the count of failing points.
  The user decides whether that count is acceptable: request more
  precision, or correct the broad points in postprocessing at the
  setting the test script chooses.
- Keep each active non-Limber early exit on in MCMC unless the test
  requires turning it off. For Fisher derivatives, disable all active
  real-space non-Limber early exits. Set the gg and gs tolerances to
  zero, and also the ss tolerance when `adopt_limber_ss: 0`.
- Each example's MCMC setting comes from a scripted selection on its own
  focused sample (ΛCDM or w0wa) by golden rule 1; w0wa examples keep the
  ΛCDM setting when it passes on the w0wa focused sample. An example of a
  combination with no selection of its own takes the CosmoLike options its
  class yaml inherits and the CAMB set of the same selection
  (golden rule 11).
- Tests test the settings an MCMC run uses. Only the high-accuracy
  reference is frozen at the highest settings.
- Notebooks write numerical and Fisher settings as literals. They never
  read them from a yaml.
- The EMUL2 w0 and w0 + wa caps of the emulator-friendly region (SKILL.md)
  keep their `EMULATOR_BOX_CAPS` values until the H(z) emulator is
  retrained. The maintainer then revisits them, and every EMUL2 yaml and
  test sample changes with them.

## Repository

- Projects stay independent: each repeats the common core of yamls,
  tests and README structure, by design. Do not refactor shared pieces
  out of the projects. README text is the exception: generic test
  method and commands that differ only by the project name are written
  once in the shared test units README of Cosmolike Core (SKILL.md
  Section 3.0b); each guide keeps its results, survey facts and a short
  explanation of each check.
- Every Cosmolike project uses lsst_y1's folder layout: EVALUATE
  examples at the root, then `mcmc/` (MCMC, NAUTILUS, EMCEE), `min/`,
  `prof/` (PROFILE, SCAN), `poly/` and `post/`.
- `interface/` holds two files, as in lsst_y1: the compiled-module stub
  and one notebook-wrapper module.
- No file moves, renames or restructuring without the maintainer's
  agreement. Old files that no code reads are deleted; search for
  readers first.
- `des_3pcf/chains/rafael` stays: it holds an external collaborator's
  chains.
- des_3pcf never imports or runs fastnc or other external originals; it
  reads only saved JSON fixtures.
- Red-team reports (`notes/review_redeye_team/`) and design
  conversations with AI agents never enter git.
- `to_reproduce/` is local only: the repository-root `.gitignore` keeps
  it out of every repository, the SBU-COSMOLIKE fork included. No
  tracked file of Cocoa, Cosmolike Core or a project reads it or sends
  readers to it; committed records that name it as provenance stay.
