#!/bin/bash
# ----------------------------------------------------------------------------
# start_cocoa.sh: activate a Cocoa session in the current shell.
#
# Run as `source start_cocoa.sh` from this folder, with the cocoa conda
# environment already active. It reads set_installation_options.sh, saves
# the system variables it is about to modify (flags_save_old.sh), exports
# ROOTDIR and the library/python paths the compiled codes need, and
# creates the symlinks that expose the installed projects and theory
# blocks inside cobaya. Internal stops preserve these links. The guard just
# below refuses execution: an executed script could not change this
# shell's environment, so running it that way would silently do nothing.
# ----------------------------------------------------------------------------
if [[ ! "${BASH_SOURCE[0]}" != "$0" ]]; then
  FILE="$(basename ${BASH_SOURCE[0]})"
  MSG="\033[0;31m ${FILE} must be sourced (not executed as program)"
  MSG2=", e.g.: \n source ${FILE}\033[0m"
  echo -e "${MSG}${MSG2}"
  unset FILE MSG MSG2
  exit 1
fi

if [ -n "${ROOTDIR}" ]; then
  COCOA_NEXT_OPTIONS=${SET_INSTALLATION_OPTIONS:-}
  source ./stop_cocoa.sh --preserve-links || { unset COCOA_NEXT_OPTIONS; return 1; }
  if [ -n "$COCOA_NEXT_OPTIONS" ]; then
    export SET_INSTALLATION_OPTIONS="$COCOA_NEXT_OPTIONS"
  fi
  unset COCOA_NEXT_OPTIONS
fi

error_start_cocoa () {
  local FILE="$(basename ${BASH_SOURCE[0]})"
  local MSG="\033[0;31m (${FILE}) we cannot run "
  local MSG2="\033[0m"
  echo -e "${MSG}${1:?}${MSG2}"
  unset -f error_start_cocoa
  if [ -n "${ROOTDIR:-}" ]; then
    source "${ROOTDIR}/stop_cocoa.sh" --preserve-links
  elif [ -n "${OLD_PATH+x}" ]; then
    source ./installation_scripts/flags_recover_old.sh
    unset -v SET_INSTALLATION_OPTIONS
  fi
  return 1
}

# ----------------------------------------------------------------------------
# ------------------------------ Basic Settings ------------------------------
# ----------------------------------------------------------------------------

source $(pwd -P)/installation_scripts/flags_save_old.sh
if [ $? -ne 0 ]; then
  error_start_cocoa 'script flags_save_old.sh'; return 1;
fi

# note: here is where we define env flag ROOTDIR as $(pwd -P)
source ${SET_INSTALLATION_OPTIONS:-"set_installation_options.sh"}
if [ $? -ne 0 ]; then
  error_start_cocoa 'script set_installation_options.sh'; return 1;
fi

if [ -n "${MINICONDA_INSTALLATION}" ]; then
  if [ -z ${CONDA_PREFIX} ]; then
    error_start_cocoa "conda environment activation"; return 1;
  fi
fi

# ----------------------------------------------------------------------------
# ---------------------- Activate Virtual Environment ------------------------
# ----------------------------------------------------------------------------

source "${ROOTDIR:?}/.local/bin/activate"
if [ $? -ne 0 ]; then
  error_start_cocoa "cocoa private python environment activation"; return 1;
fi

# A compile script that sources this file on NFS or GPFS writes no bytecode.
# Every other start calls cocoa_prepare_bytecode (flags_derived.sh), which
# does nothing outside NFS or GPFS.
if [[ "${COCOA_NFS_INSTALL:-}" == 1 && "${BASH_SOURCE[1]:-}" == *compile_*.sh ]]; then
  export PYTHONDONTWRITEBYTECODE=1
  unset PYTHONPYCACHEPREFIX
else
  cocoa_prepare_bytecode || { error_start_cocoa "Python cache"; return 1; }
fi

source "${ROOTDIR:?}/installation_scripts/flags_set_new.sh"
if [ $? -ne 0 ]; then
  error_start_cocoa 'script flags_set_new.sh'; return 1;
fi

# ----------------------------------------------------------------------------
# ----------------------------- PLANCK LIKELIHOOD ----------------------------
# ----------------------------------------------------------------------------

if [ -z "${IGNORE_PLANCK_COMPILATION}" ]; then
  
  if [ -n "${CLIK_PATH}" ]; then
    export OLD_CLIK_PATH=$CLIK_PATH
  else
    export OLD_CLIK_PATH="x"
  fi

  if [ -n "${CLIK_DATA}" ]; then
    export OLD_CLIK_DATA=$CLIK_DATA
  else
    export OLD_CLIK_DATA="x"
  fi

  if [ -n "${CLIK_PLUGIN}" ]; then
    export OLD_CLIK_PLUGIN=$CLIK_PLUGIN
  else
    export OLD_CLIK_PLUGIN="x"
  fi
  
  export CLIK_PATH="${ROOTDIR:?}/.local"

  export CLIK_DATA="${ROOTDIR:?}/.local/share/clik"

  export CLIK_PLUGIN=rel2015

fi

# ----------------------------------------------------------------------------
# A concurrent start must never remove a link that another process reads.
"${PYTHON3:?}" -IBS "${ROOTDIR:?}/installation_scripts/managed_links.py" start external || {
  error_start_cocoa "external links"
  return 1
}

# --------------------------- BACCO Bispectrum -------------------------------
if [[ -z "${IGNORE_BACCO_BISPECTRUM_CODE:-}" ]]; then
  COBTH="${ROOTDIR:?}/cobaya/cobaya/theories"
  TMP="${ROOTDIR}/external_modules/code/${COSMOLIKE_NAME:-cosmolike_core}/theory/bacco_bispectrum"
  if [[ ! -L "$COBTH/bacco_bispectrum" ]]; then
    ln -s "$TMP" "$COBTH/" >>"${OUT1:?}" 2>/dev/null || :
  fi
  if [[ ! -L "$COBTH/bacco_bispectrum" || "$(readlink "$COBTH/bacco_bispectrum")" != "$TMP" ]]; then
    echo "BACCO link conflict at $COBTH/bacco_bispectrum. Expected a link to $TMP." >&2
    unset COBTH TMP
    error_start_cocoa "BACCO registration"
    return 1
  fi
  unset COBTH TMP
fi

source "${ROOTDIR:?}/installation_scripts/start_all_projects.sh" || {
  error_start_cocoa "start_all_projects.sh"
  return 1
}
unset -f error_start_cocoa
