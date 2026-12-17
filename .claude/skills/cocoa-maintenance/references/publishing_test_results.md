# Publishing data-vector test results

Rule 18 keeps the options and publishing scripts that write into the
repository out of the READMEs; the maintainer's agent uses them to publish
a finished run: the records and figures under `tests/`, the generated
tables of the guide, the selected settings in the yamls and the frozen
snapshot. This file lists them, with lsst_y1 as the example project; the
other projects use the same scripts under their own folder. Commands run from
`Cocoa/` with `start_cocoa.sh` sourced. `JOB_ID` is the run folder under
`projects/lsst_y1/chains/data_vector_tests/`.

## Publish a run

The published records under `tests/` change only when a run is
published.

**Step :one:**: Publish the run.

```bash
source projects/lsst_y1/tests/data_vector/publish_run.sh projects/lsst_y1/chains/data_vector_tests/JOB_ID
```

The script:

- copies the run's records, figures and new reference-store entries
  into `tests/`;
- copies the text records of the hybrid-emulator test (`e5_<probe>/` of
  the run folder) and of the FoM screens (`fom_<probe>/`) into their
  published folders;
- copies the run's working yamls into `tests/baseline_yamls/`;
- lists the changed files.

**Step :two:**: Review the changed files with `git diff` before
committing them.

A run writes new reference-store entries into its own store
(`tests/data_vector/references/` of the run folder); `publish_run.sh`
copies them into the committed store. Keep the reference store in the
run's archive when the run is to be published.

## Write the README tables

Each result table of the guide follows a line `<!-- results: KEY -->`
(invisible on GitHub) and is written from a run's records by
`update_readme_results.py`; each figure is redrawn from the same records
by its producer. The guide's text explains how to read each table and
repeats none of its numbers. Publish the run's records first (Publish a
run), then write the tables from the same run.

**Step :one:**: Write every table and figure of the run into one folder.

```bash
python projects/lsst_y1/tests/data_vector/update_readme_results.py --run lsst_y1_run_JOB_ID.tar.xz
```

A tar is extracted into `chains/data_vector_tests/JOB_ID/` (a folder
there is used as it is). The output goes to
`chains/readme_results/JOB_ID/`:

- `README_results.md`: every table under its key, ready to paste over
  the table that follows the same key in the guide;
- `figures/` and `w0wa_accuracy/`: every figure, under the path the
  guide uses.

The terminal lists each figure as redrawn, copied from the run (the
photo-z figures and the hybrid-emulator figures, which need a model or
come from the run's `e5_<probe>/` folders) or `FAILED`, and each table
it could not write, with the record it misses. It exits with status 1
if anything failed. `--tables-only` writes the tables and draws no
figure; `--output FOLDER` names another output folder.

**Step :two:**: Install the tables and figures.

```bash
python projects/lsst_y1/tests/data_vector/update_readme_results.py --run projects/lsst_y1/chains/data_vector_tests/JOB_ID --install
```

The script replaces the table after each marker of the guide and copies
the figures into `tests/data_vector/`. It replaces every marked table;
to change one table only, paste that table from `README_results.md`.
Review the change with `git diff` and commit it with the records of
Publish a run.

Tables still copied by hand from a record:

- lsst_y1 and roman_real: the radial endpoint checks table, from the test
  output of `test_nonlimber_endpoint.py` (the run logs its pytest steps
  without the per-test lines a formatter needs);
- des_y3: the joint-refinement table, from the joint-refinement records.

## Publish one check's record or figure

Without the flag, each script below writes into `chains/` or into the
folder its command names. The flag in the table writes into the
published folder instead, or copies a record from `chains/` there.

| Script | Flag | What it writes |
| --- | --- | --- |
| `generate_native_integration_figure.py` | `--output projects/lsst_y1/tests/data_vector/figures` | the published native-integration figure |
| `nonlimber_limber_scan.py` | `--install` | copies the focused and broad records into `figures/`; prints `CHANGED` when a decision changed |
| `nonlimber_settings_scan.py` | `--install-record projects/lsst_y1/chains/nonlimber_settings_scan/nonlimber_settings_scan.txt` | copies the broad record onto the published one |
| `nonlimber_settings_scan.py` | `--apply-selection PATH --write-yamls` | writes the MCMC setting of a focused record into the yamls and publishes that record |
| `nonlimber_joint_refinement.py` | `--output-dir projects/lsst_y1/tests/data_vector/figures` | the three records of the joint refinement |
| `accuracy_grid_scan.py` | `--install projects/lsst_y1/chains/accuracy_grid_scan` | copies the grid-scan records into `figures/` |
| `plot_accuracy_grid_scans.py` | `--input projects/lsst_y1/tests/data_vector/figures --prefix accuracy_grid_ --output projects/lsst_y1/tests/data_vector/figures` | the published grid-check figure, redrawn from the installed records |
| `test_nonlimber.py` | `--bias-study redraw-comparison --output NEW --install` | copies the quadratic-bias points, comparison and figures into `figures/nonlimber_bias250/` and writes its receipt |
| `plot_cosmolike_postprocessing.py` | `--output projects/lsst_y1/tests/data_vector/w0wa_accuracy` | the published postprocessing-scan figures of both probes |
| `plot_lcdm_w0wa_space.py` | `--output projects/lsst_y1/tests/data_vector/figures/lcdm_w0wa_space.png` | the published figure of the ΛCDM and w0wa focused points |
| `score_w0wa_broad_baseline.py` | `--install` | the scorer's record beside `results.json` in `w0wa_accuracy/<probe>/` |
| `plot_lcdm_w0wa_accuracy.py` | `--output projects/lsst_y1/tests/data_vector/w0wa_accuracy/3x2pt/lcdm_w0wa_accuracy.png` | the published figure of the ΛCDM and w0wa distances |
| `generate_photoz_convention_figure.py` | `--output-dir projects/lsst_y1/tests/data_vector/figures` | overwrites the two published photo-z PNGs |
| `test_fastpt.py` (pytest) | `--install-records` | the records of the CFASTPT against FAST-PT sweep |
| `external_modules/code/cosmolike_core/shared_test_units/plot_fastpt_sweep.py` | a second argument in `projects/lsst_y1/tests/data_vector/figures/` | the published FAST-PT comparison figure |
| `test_accuracy.py` | `--install-native SCAN_DIRECTORY` | copies the native-integration scan records into `figures/` |
| `test_accuracy.py` (apply mode) | `--write-yamls` | writes the selected native setting into the yamls and publishes its records |
| `test_accuracy.py diagnose` | `--install` | copies a completed accuracy diagnosis into `tests/data_vector/figures/accuracy_diagnostic/` |
| `test_w0wa_accuracy.py` | `--apply-selection --write-yamls` | writes the selected w0wa settings into the yamls |
| `accuracy_grid_scan.py`, `nonlimber_boost_scan.py` | `--apply-selection FOCUSED_RECORD` | writes the selected grid or radial-boost setting into the yamls |
| `test_matter_power.py` | `--ee2-benchmark NEW_FOLDER --install` | the records of the EE2 modification benchmark |

`test_w0wa_accuracy.py` deviates from rule 18: its default `--output`
is `tests/data_vector/w0wa_accuracy/`, so a run without `--output`
writes its records into the published folder. Moving that default to
`chains/` is a code change (rule 16). Within an end-to-end run all
records go to the run folder.

## Apply settings to yamls

A run changes no yaml: its `recommended_settings.tsv` lists the
settings the run selected. `apply_selected_settings.py` writes them into
the project's yamls: into an example yaml that states the setting, else
into the likelihood yaml (`likelihood/*.yaml`) that holds its default,
and into the w0wa MCMC examples. It never writes
`tests/baseline_yamls/`; `publish_run.sh` copies the run's working yamls
there. Run it only after the maintainer decides to adopt the selection.

**Step :one:**: Write the selected settings into the project yamls.

```bash
python projects/lsst_y1/tests/data_vector/apply_selected_settings.py --from-report projects/lsst_y1/chains/data_vector_tests/JOB_ID/recommended_settings.tsv --change-log projects/lsst_y1/chains/data_vector_tests/JOB_ID/yaml_changes.tsv
```

**Step :two:**: Review the yaml changes with `git diff` before
committing them.

If a yaml changed after the run, the command leaves that yaml as it is,
prints the key's value in the file, in the run and in the report, and
exits with status 1. Apply that line of `recommended_settings.tsv` by
hand. The non-Limber settings scan has its own mode for its focused
record (`--apply-selection PATH`, with `--write-yamls` to write; the
docstring of `nonlimber_settings_scan.py`).

## Refresh the snapshot

Follow the refreeze procedure in `references/project_tests.md`, Section 1.

## Install a Fisher calibration

A candidate Fisher calibration (`check_fom_convergence.py
--save-fisher-contours`, written to
`chains/fisher_reference_candidate/<probe>/reference/`) is checked
against the physics, data selection and priors of the probe before its
contour files are copied into `tests/fisher_reference/`. The saved joint
comparison points and their provenance records stay as they are.
`fisher_region.py` (`draw`, `compute`, `summarize`, `matched-benchmark`)
writes into `tests/fisher_reference/` only with `--install`.
