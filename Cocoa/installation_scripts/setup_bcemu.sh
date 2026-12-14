#!/bin/bash
# ------------------------------------------------------------------------------
# setup_bcemu.sh: download BCemu (baryonic correction model emulators).
#
# Sourced, never executed (only `source` keeps its environment changes).
# setup_cocoa.sh runs it during a full installation, and sourcing it on its
# own redoes just this package (see the README FAQ on installing a single
# package). Setup scripts MAY use the internet (git clone, wget, pip index);
# the matching compile step never does, so anything that must be downloaded
# happens here.
#
# To repair a cached installation on a node with internet access, run
# source installation_scripts/setup_bcemu.sh --models-only
# from the activated Cocoa/ folder. This leaves the code and present files
# in place and checks the same models as a new installation.
# Skipped (return 99) when IGNORE_BCEMU_CODE is set. On failure
# error() names the failing step and unsets everything defined here; on
# success the script returns 55, the value the runner caches so a finished
# step is not repeated.
# ------------------------------------------------------------------------------
if [ -n "${IGNORE_BCEMU_CODE:-}" ]; then
  return 99
fi

if [ -z "${ROOTDIR:-}" ]; then
  source start_cocoa.sh || { pfail 'ROOTDIR'; return 1; }
fi

# parenthesis = run in a subshell
( source "${ROOTDIR:?}/installation_scripts/flags_check.sh" ) || return 1;

# unset_env_vars: forget every variable the body defines. Sourced scripts
# share the caller's shell, so anything not unset here would leak into the
# user's environment. cdroot returns to the directory the user launched from.

# Retry only network work. A failed local checkout is not a network failure.
# Ten attempts means at most nine waits; success returns immediately.
gitfetch() {
  local ATTEMPT=1
  local ARGS=""
  if ! [[ "${GIT_NETWORK_MAX_ATTEMPTS:-10}" =~ ^[1-9][0-9]*$ ]] ||
     ! [[ "${GIT_NETWORK_RETRY_DELAY:-5}" =~ ^[0-9]+$ ]]; then
    echo "Git retries require a positive attempt count and a nonnegative delay" >&2
    return 1
  fi
  while [ "${ATTEMPT}" -le "${GIT_NETWORK_MAX_ATTEMPTS:-10}" ]; do
    # Recheck after each failure: an interrupted fetch may have unshallowed
    # the repository before a later part of that same fetch failed.
    ARGS=""
    if [ "$("${GIT:?}" rev-parse --is-shallow-repository)" = "true" ]; then
      ARGS="--unshallow"
    fi
    if "${GIT:?}" fetch ${ARGS} --all --tags --prune; then
      return 0
    fi
    if [ "${ATTEMPT}" -ge "${GIT_NETWORK_MAX_ATTEMPTS:-10}" ]; then
      return 1
    fi
    echo "GIT FETCH attempt ${ATTEMPT} failed; retrying in ${GIT_NETWORK_RETRY_DELAY:-5}s" >&2
    sleep "${GIT_NETWORK_RETRY_DELAY:-5}" || return 1
    ATTEMPT=$((ATTEMPT + 1))
  done
  return 1
}

# Arguments: destination, URL, then the ordinary git clone options.
# Clone into a temporary sibling directory. A failed recursive clone can
# leave files behind; only publish the destination after the clone succeeds.
# We remove only the temporary directory created by this call.
gitclone() {
  local DESTINATION="${1:?}"
  # Accept folder names written with a trailing slash as well.
  DESTINATION="${DESTINATION%/}"
  local URL="${2:?}"
  local TEMP=""
  local ATTEMPT=1
  shift 2
  if [ -e "${DESTINATION}" ]; then
    echo "GIT CLONE destination already exists: ${DESTINATION}" >&2
    return 1
  fi
  if ! [[ "${GIT_NETWORK_MAX_ATTEMPTS:-10}" =~ ^[1-9][0-9]*$ ]] ||
     ! [[ "${GIT_NETWORK_RETRY_DELAY:-5}" =~ ^[0-9]+$ ]]; then
    echo "Git retries require a positive attempt count and a nonnegative delay" >&2
    return 1
  fi
  while [ "${ATTEMPT}" -le "${GIT_NETWORK_MAX_ATTEMPTS:-10}" ]; do
    TEMP=$(mktemp -d "${DESTINATION}.clone.XXXXXX") || return 1
    # "$@" passes the remaining clone options without changing their quoting.
    if "${GIT:?}" clone "${URL}" "$@" "${TEMP}/repo"; then
      mv "${TEMP}/repo" "${DESTINATION}" || return 1
      rmdir "${TEMP}" || return 1
      return 0
    fi
    rm -rf "${TEMP:?}"
    if [ "${ATTEMPT}" -ge "${GIT_NETWORK_MAX_ATTEMPTS:-10}" ]; then
      return 1
    fi
    echo "GIT CLONE attempt ${ATTEMPT} failed; retrying in ${GIT_NETWORK_RETRY_DELAY:-5}s" >&2
    sleep "${GIT_NETWORK_RETRY_DELAY:-5}" || return 1
    ATTEMPT=$((ATTEMPT + 1))
  done
  return 1
}

unset_env_vars () {
  unset -v REQUESTED_REF SETUP_NEW_CLONE
  unset -v URL CCIL ECODEF FOLDER PACKDIR PLIB
  cdroot || return 1;
}

# unset_env_funcs: forget every helper function defined below (functions leak
# into the user's shell exactly like variables).
unset_env_funcs () {
  unset -f gitclone gitfetch
  unset -f cdfolder cpfolder error cpfile bcemu_models
  unset -f unset_env_vars unset_env_funcs
  cdroot || return 1;
}

# unset_all: the single cleanup entry point: variables, then functions, then
# itself.
unset_all () {
  unset_env_vars
  unset_env_funcs
  unset -f unset_all
  cdroot || return 1;
}

# error: print which step failed (fail_script_msg names this script and the
# message) and run the FULL cleanup. A call site whose helper already routes
# through error() therefore uses plain `|| return 1`; adding another unset_all
# there would run the cleanup twice.
error () {
  fail_script_msg "$(basename "${BASH_SOURCE[0]}")" "${1}"
  unset_all || return 1
}

# cdfolder: cd that reports the target and cleans up on failure.
cdfolder() {
  cd "${1:?}" 2>"/dev/null" || { error "CD FOLDER: ${1}"; return 1; }
}

# cpfolder: recursive copy that reports source/target and cleans up on
# failure.
cpfolder() {
  cp -r "${1:?}" "${2:?}"  \
    2>"/dev/null" || { error "CP FOLDER ${1} on ${2}"; return 1; }
}

# BCemu reports some failed transfers without raising an exception. Load
# both models as bfmt does before setup can mark this package complete.
# A retry downloads only missing files, including individual 2025 transforms.
bcemu_models () {
  (
    env PYTHONPATH="${PLIB:?}:${PYTHONPATH:-}" "${PYTHON3:?}" \
      - "${PLIB:?}/BCemu" <<'PY'
from pathlib import Path
import sys
import time

import BCemu
from BCemu.download import download_emulators

package = Path(sys.argv[1]).resolve()
if Path(BCemu.__file__).resolve().parent != package:
    raise ImportError(f"Expected the Cocoa installation at {package}")

for attempt in range(3):
    download_emulators(model_name="BCemu2021")
    download_emulators(model_name="BCemu2025")
    try:
        BCemu.BCM_7param(verbose=False)
        BCemu.BCemu2025(backend="numpy", model_dir=str(package / "input_data"))
        break
    except FileNotFoundError as missing:
        if attempt == 2:
            raise
        print(f"Retrying missing BCemu data in 5 seconds. {missing}", flush=True)
        time.sleep(5)
PY
  ) >>${OUT1:?} 2>>${OUT2:?} || { error "BCEMU MODEL FILES"; return 1; }
}

# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------

unset_env_vars || return 1

PLIB="${ROOTDIR:?}/.local/lib/python${PYTHON_VERSION:?}/site-packages"

# A cached setup can have the package and metadata but only some of the
# trained models. Reinstalling the code would discard the working files.
if [ "${1:-}" = "--models-only" ]; then
  if [ ! -f "${PLIB:?}/BCemu/__init__.py" ]; then
    error "BCEMU NOT INSTALLED: source installation_scripts/setup_bcemu.sh"
    return 1
  fi
  ptop "CHECKING BCEMU MODEL FILES" || { unset_all; return 1; }
  bcemu_models || return 1
  pbottom "CHECKING BCEMU MODEL FILES" || { unset_all; return 1; }
  unset_all || return 1
  return 55
fi

CCIL="${ROOTDIR:?}/../cocoa_installation_libraries"

# E = EXTERNAL, CODE, F=FODLER
ECODEF="${ROOTDIR:?}/external_modules/code"

URL="${BCEMU_URL:-"https://github.com/sambit-giri/BCemu.git"}"

FOLDER="${BCEMU_NAME:-"bcemu"}"

PACKDIR="${ECODEF:?}/${FOLDER:?}"
ptop "INSTALLING BARYONIC BCEMU FEEDBACK MODELS" || { unset_all; return 1; }

# ----------------------------------------------------------------------------
# In case this script is called twice ----------------------------------------
# ----------------------------------------------------------------------------
if [ -n "${OVERWRITE_EXISTING_BCEMU_CODE:-}" ]; then
  rm -rf "${PACKDIR:?}"
fi

if [ ! -d "${PACKDIR:?}" ]; then
  echo "${PACKDIR:?}"

  cdfolder "${ECODEF:?}" || return 1;

  gitclone "${PACKDIR:?}" "${URL:?}" --depth ${GIT_CLONE_MAXIMUM_DEPTH:-1000} --recursive --no-single-branch \
    >>${OUT1:?} 2>>${OUT2:?} || { error "${EC15:?}"; return 1; }
fi

# Resolve the requested revision on reruns too. A local pin needs no fetch.
cdfolder "${PACKDIR:?}" || return 1;
if [ ! -d .git ] && [ ! -f .git ]; then
  error "DIRECTORY IS NOT A GIT CHECKOUT: ${PACKDIR}"; return 1;
fi
REQUESTED_REF=""
if [ -n "${BCEMU_GIT_COMMIT:-}" ]; then
  REQUESTED_REF="${BCEMU_GIT_COMMIT}"
elif [ -n "${BCEMU_GIT_BRANCH:-}" ]; then
  REQUESTED_REF="origin/${BCEMU_GIT_BRANCH}"
elif [ -n "${BCEMU_GIT_TAG:-}" ]; then
  REQUESTED_REF="refs/tags/${BCEMU_GIT_TAG}"
fi
if [ -n "${REQUESTED_REF}" ]; then
  if ! "${GIT:?}" cat-file -e "${REQUESTED_REF}^{commit}" 2>/dev/null; then
    gitfetch >>${OUT1:?} 2>>${OUT2:?} || { error "BCEMU GIT FETCH"; return 1; }
  fi
  if [ -z "${BCEMU_GIT_COMMIT:-}" ] && [ -n "${BCEMU_GIT_BRANCH:-}" ]; then
    # Keep an existing local branch (including local commits); do not reset it.
    if "${GIT:?}" show-ref --verify --quiet "refs/heads/${BCEMU_GIT_BRANCH}"; then
      "${GIT:?}" checkout "${BCEMU_GIT_BRANCH}" \
        >>${OUT1:?} 2>>${OUT2:?} || { error "${EC16:?}"; return 1; }
    else
      "${GIT:?}" checkout -b "${BCEMU_GIT_BRANCH}" "${REQUESTED_REF}" \
        >>${OUT1:?} 2>>${OUT2:?} || { error "${EC16:?}"; return 1; }
    fi
  else
    # Detached tags and commits are repeatable without creating a TMP branch.
    "${GIT:?}" checkout --detach "${REQUESTED_REF}" \
      >>${OUT1:?} 2>>${OUT2:?} || { error "${EC16:?}"; return 1; }
  fi
fi

# Cocoa patch: BCemu's __init__ imports its spectra module, which imports camb
# at package import. That hijacks cobaya's path-checked CAMB load (bfmt only
# needs the BCM_* emulator, not BCemu's CAMB helpers). Drop the import.
sed --in-place --regexp-extended \
  's@^from \.spectra import@#from .spectra import@' \
  "${PACKDIR:?}/src/BCemu/__init__.py" \
  2>>${OUT2:?} || { error "SED BCEMU SPECTRA PATCH"; return 1; }

# ------------------------------------------------------------------------------
# Install BCemu on .local and download its trained emulator files. Both steps
# may need internet and therefore live in setup (not compile): compile_*.sh
# scripts must stay offline-safe (they may run on compute nodes)
# ------------------------------------------------------------------------------

rm -rf "${PLIB:?}/BCemu"
rm -rf "${PLIB:?}"/BCemu-*
rm -rf "${PLIB:?}"/bcemu-*

(
  env CXX="${CXX_COMPILER:?}" CC="${C_COMPILER:?}" \
    ${PIP3:?} install "${PACKDIR:?}" \
      --no-dependencies \
      --prefix="${ROOTDIR:?}/.local" \
      --no-index \
      --no-build-isolation
) >>${OUT1:?} 2>>${OUT2:?} || { error "${EC3:?}"; return 1; }

bcemu_models || return 1

cdfolder "${ROOTDIR:?}" || return 1;

pbottom "INSTALLING BARYONIC BCEMU FEEDBACK MODELS" || { unset_all; return 1; }

# ---------------------------------------------------------------------------

unset_all || return 1

#-------------------------------------------------------------------------------

return 55; # why this odd number? Setup_cocoa will cache this installation only
           #   if this script runs entirely. What if the user close the terminal
           #   or the system shuts down in the middle of a git clone?
           #   In this case, PACKDIR would exists, but it is corrupted

# ------------------------------------------------------------------------------
# ------------------------------------------------------------------------------
# ------------------------------------------------------------------------------
