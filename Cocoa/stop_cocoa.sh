#!/bin/bash
# ----------------------------------------------------------------------------
# stop_cocoa.sh: deactivate the Cocoa session started by start_cocoa.sh.
#
# Run as `source stop_cocoa.sh --preserve-links` while another terminal, a
# running chain or a queued or requeued job may still use this checkout. It
# restores only this shell. Plain `source stop_cocoa.sh`, typed at an
# interactive prompt in this checkout's Cocoa folder and outside a Slurm job,
# also removes the symbolic links that Cocoa manages in this checkout. It
# does so with this checkout active or with no Cocoa active, for example
# after a start that failed. A stop called from start_cocoa.sh,
# setup_cocoa.sh, compile_cocoa.sh or any other script, from a shell
# function or in a subshell keeps the links. So does a stop with any other
# argument: at an interactive prompt it also prints the usage and returns
# failure. Either way it unsets every key and function Cocoa defined
# (flags_impl_unset_keys.sh) and restores the saved system variables
# (flags_recover_old.sh). The script cannot see who else uses the checkout.
# The guard just below refuses execution for the same reason start_cocoa.sh
# does.
# ----------------------------------------------------------------------------
if [[ ! "${BASH_SOURCE[0]}" != "$0" ]]; then
  FILE="$(basename ${BASH_SOURCE[0]})"
  MSG="\033[0;31m ${FILE} must be sourced (not executed as program)"
  MSG2=", e.g.: \n source ${FILE}\033[0m"
  echo -e "${MSG}${MSG2}"
  unset FILE MSG MSG2
  exit 1
fi

# Only a stop typed by the user removes links. It needs no argument, an
# interactive shell, a call typed at the prompt (not sourced by a script or a
# shell function, and not run in a subshell), no Slurm job, and this
# checkout's stop_cocoa.sh run from its own Cocoa folder, with this checkout
# active or no Cocoa active. Every other call only restores the shell.
# Without --preserve-links it also prints that it kept the links.
unset COCOA_STOP_FAILED
if [[ $# -eq 1 && "${1:-}" == --preserve-links ]]; then
  :
elif [[ $- != *i* || ${#BASH_SOURCE[@]} -ne 1 || ${#FUNCNAME[@]} -gt 1 ||
        ${BASH_SUBSHELL:-0} -ne 0 || -n "${SLURM_JOB_ID:-}" || -n "${SLURM_JOBID:-}" ]]; then
  echo "Preserving CoCoA links for this script or job." >&2
elif [[ $# -ne 0 ]]; then
  echo "Preserving links. Usage: source stop_cocoa.sh [--preserve-links]" >&2
  COCOA_STOP_FAILED=1
elif [[ ! "${BASH_SOURCE[0]}" -ef ./stop_cocoa.sh ||
        ( -n "${ROOTDIR:-}" && ! "$PWD" -ef "$ROOTDIR" ) ]]; then
  echo "Preserving links. Active checkout: ${ROOTDIR:-none}. Current directory: ${PWD}." >&2
elif [[ -x .local/bin/python3 ]]; then
  (
    ROOTDIR=$(pwd -P) || return 1
    export ROOTDIR

# The DES 3PCF integration test sources this block and its counterpart in start.
# --------------------------- BACCO Bispectrum -------------------------------
if [[ -L "${ROOTDIR:?}/cobaya/cobaya/theories/bacco_bispectrum" ]]; then
  COBTH="${ROOTDIR:?}/cobaya/cobaya/theories"
  TMP=$(readlink "$COBTH/bacco_bispectrum")
  FOLDER=${TMP#"${ROOTDIR}/external_modules/code/"}
  FOLDER=${FOLDER%/theory/bacco_bispectrum}
  if [[ "$(cd -P "$COBTH" && pwd -P)" == "$COBTH" &&
        -n "$FOLDER" && "$FOLDER" != */* && "$FOLDER" != . && "$FOLDER" != .. &&
        "$TMP" == "${ROOTDIR}/external_modules/code/${FOLDER}/theory/bacco_bispectrum" ]]; then
    rm -f "${COBTH:?}/bacco_bispectrum" || return 1
  else
    echo "Kept unmanaged link $COBTH/bacco_bispectrum -> $TMP" >&2
  fi
  unset COBTH TMP FOLDER
fi

    "${ROOTDIR:?}/.local/bin/python3" -IBS "${ROOTDIR}/installation_scripts/managed_links.py" stop all
  ) || COCOA_STOP_FAILED=1
else
  echo "Preserving CoCoA links because .local/bin/python3 is missing or not executable." >&2
fi

if [ -z "${ROOTDIR:-}" ]; then
  if [ -n "${COCOA_STOP_FAILED:-}" ]; then
    unset COCOA_STOP_FAILED
    return 1
  fi
  return 0
fi

if [[ -n "${VIRTUAL_ENV:-}" && "${VIRTUAL_ENV}" -ef "${ROOTDIR}/.local" ]] &&
   command -v deactivate >/dev/null 2>&1; then
  deactivate || COCOA_STOP_FAILED=1
fi

error_stop_cocoa () {
  local FILE="$(basename ${BASH_SOURCE[0]})"
  local MSG="\033[0;31m (${FILE}) we cannot run "
  local MSG2="\033[0m"
  echo -e "${MSG}${1:?}${MSG2}" 2>"/dev/null"
  unset -f error_stop_cocoa
  unset -v COCOA_STOP_FAILED
  source "${ROOTDIR:?}/installation_scripts/flags_impl_unset_keys.sh" 2>"/dev/null"
  unset -v ROOTDIR SETUP_COBAYA START_COCOA_DONE fail
  unset -v SETUP_PREREQUISITE_DONE SET_INSTALLATION_OPTIONS
  return 1
}

source "${ROOTDIR:?}/installation_scripts/flags_recover_old.sh"
if [ $? -ne 0 ]; then
  error_stop_cocoa 'script installation_scripts/flags_recover_old.sh'; 
  return 1;
fi

# ----------------------------------------------------------------------------
# ----------------------------- PLANCK LIKELIHOOD ----------------------------
# ----------------------------------------------------------------------------

if [ -z "${IGNORE_PLANCK_COMPILATION}" ]; then
  if [ -n "${OLD_CLIK_PATH}" ]; then
    if [ "${OLD_CLIK_PATH}" != "x" ]; then
      export CLIK_PATH=$OLD_CLIK_PATH
    else
      unset CLIK_PATH
    fi
    unset OLD_CLIK_PATH
  fi

  if [ -n "${OLD_CLIK_DATA}" ]; then
    if [ "${OLD_CLIK_DATA}" != "x" ]; then
      export CLIK_DATA=$OLD_CLIK_DATA
    else
      unset CLIK_DATA
    fi
    unset OLD_CLIK_DATA
  fi

  if [ -n "${OLD_CLIK_PLUGIN}" ]; then
    if [ "${OLD_CLIK_PLUGIN}" != "x" ]; then
      export CLIK_PLUGIN=$OLD_CLIK_PLUGIN
    else
      unset CLIK_PLUGIN
    fi
    unset OLD_CLIK_PLUGIN
  fi
fi

# ----------------------------------------------------------------------------
source "${ROOTDIR:?}/installation_scripts/flags_impl_unset_keys.sh" 2>"/dev/null"
unset -v ROOTDIR SETUP_COBAYA START_COCOA_DONE fail
unset -v SETUP_PREREQUISITE_DONE SET_INSTALLATION_OPTIONS

# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------

if [ -n "${COCOA_STOP_FAILED:-}" ]; then
  unset COCOA_STOP_FAILED
  return 1
fi
return 0
