# External data

# Table of contents

1. [Data selected by setup](#data_selected)
2. [Adding a data repository](#data_git)
3. [Adding a downloaded archive](#data_archive)

## Data selected by setup <a name="data_selected"></a>

`Cocoa/setup_cocoa.sh` sources the `DATA` array of `unxv_*.sh` scripts.
The data scripts store results below `Cocoa/external_modules/data/`.
`unxv_core_packages.sh` is the exception. It unpacks core source archives
into `cocoa_installation_libraries/`.
`Cocoa/set_installation_options.sh` sets the download keys. An active
`IGNORE_*_DATA` key skips its script. For example, LiPOP data is skipped
by default because `IGNORE_LIPOP_CMB_DATA=1` is active.

Table 1. Selected data scripts and their installation keys.

| Script | Input keys in `set_installation_options.sh` | Skip key |
|---|---|---|
| `unxv_lipop.sh` | `LIPOP_DATA_URL`, `LIPOP_DATA_VERSION` | `IGNORE_LIPOP_CMB_DATA` |
| `unxv_spt.sh` | `SPT3G_DATA_URL`, `SPT3G_DATA_GIT_COMMIT` | `IGNORE_SPT_CMB_DATA` |
| `unxv_act_dr6.sh` | `ACTDR6_LENSING_DATA_URL`, `ACTDR6_LENSING_DATA_FILE`, `ACTDR6_CMBONLY_DATA_URL`, `ACTDR6_CMBONLY_DATA_FILE`, `ACTDR6_MFLIKE_DATA_URL`, `ACTDR6_MFLIKE_DATA_FILE` | `IGNORE_ACTDR6_DATA` |
| `unxv_simons_observatory.sh` | `SO_DATA_URL`, `SO_DATA_VERSION` | `IGNORE_SIMONS_OBSERVATORY_CMB_DATA` |

The `DATA` array also runs `unxv_sn.sh`, `unxv_bao.sh`,
`unxv_h0licow.sh`, `unxv_bicep.sh`, `unxv_planck2018_basic.sh`,
`unxv_camspec.sh`, `unxv_emultrf.sh` and `unxv_cosmopower.sh`.
Read their skip keys in `set_installation_options.sh` before a full setup.

ACT DR6 has three archive inputs. The lensing, CMB-only and MFLike files
have separate URL and filename keys. The Simons Observatory data version
is `v0.8` in `set_installation_options.sh`.

From `Cocoa/`, activate the environment before sourcing one data script.
For example, this runs the ACT DR6 data step alone.

```bash
source start_cocoa.sh
source installation_scripts/unxv_act_dr6.sh
```

A skipped script returns `99`. A script that reaches its end returns `55`,
which the setup runner records as a completed step. The script's `error`
helper reports a failed operation and removes the variables and functions
it defined in the caller's shell.

## Adding a data repository <a name="data_git"></a>

Copy an existing Git data script such as `unxv_spt.sh`. The copy needs
its own `IGNORE_*_DATA` guard, URL, destination, and revision keys.
Keep the guard and the `return 99` before the script's work. Keep the
cleanup functions and the final `return 55`. Update the new script's
key names in `set_installation_options.sh` and
`installation_scripts/flags_impl_unset_keys.sh`.

```bash
cd "${ROOTDIR:?}/installation_scripts"
cp unxv_spt.sh unxv_mydataset.sh
```

Add `"unxv_mydataset.sh"` to the `DATA` array in `Cocoa/setup_cocoa.sh`.
The array orders the downloads in a full setup. Source the new script
from `Cocoa/` to check its single-package path before a full setup.

## Adding a downloaded archive <a name="data_archive"></a>

Copy `unxv_act_dr6.sh` when the data arrives as an archive. Its three
input blocks show the URL and filename pattern. Remove the blocks the
new dataset does not need. For an archive with several files,
`unxv_lipop.sh` shows a `FILE` array and uses `${FILE[$i]:?}` inside its loop.
Use the matching array element for each per-file operation.

```bash
cd "${ROOTDIR:?}/installation_scripts"
cp unxv_act_dr6.sh unxv_mydataset.sh
```

Give the copy its own skip key, URL and filename keys, destination,
cleanup names, and error messages. Add the keys to
`set_installation_options.sh` and `flags_impl_unset_keys.sh`. Add the
script to the `DATA` array in `setup_cocoa.sh`.
