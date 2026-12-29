#!/bin/bash
# ------------------------------------------------------------------------------
# compile_all_projects.sh: build and install every Cosmolike project's C/C++
# interface.
#
# Sourced, never executed (only `source` keeps its environment changes).
# compile_cocoa.sh runs it during a full installation, and sourcing it on its
# own redoes just this package (see the README FAQ on installing a single
# package). Compile scripts NEVER use the internet (they may run on compute
# nodes without network access): they only build what the matching setup
# script already downloaded.
# ------------------------------------------------------------------------------

if [ -z "${ROOTDIR:-}" ]; then
  source start_cocoa.sh || { pfail 'ROOTDIR'; return 1; }
fi

# parenthesis = run in a subshell  
( source "${ROOTDIR:?}/installation_scripts/flags_check.sh" ) || return 1;

# unset_env_vars: forget every variable the body defines. Sourced scripts
# share the caller's shell, so anything not unset here would leak into the
# user's environment. cdroot returns to the directory the user launched from.
unset_env_vars () {
  unset -v TMP TMP2 FILE FOLDER
  cdroot || return 1;
}

# unset_env_funcs: forget every helper function defined below (functions leak
# into the user's shell exactly like variables).
unset_env_funcs () {
  unset -f cdfolder cpfolder error warning
  unset -f unset_env_funcs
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
  cd "${1:?}" 2>"/dev/null" || { error "CD FOLDER ${1}"; return 1; }
}

warning () {
  warning_script_msg "$(basename "${BASH_SOURCE[0]}")" "${1}"
}
 
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------

unset_env_vars || return 1

# ------------------------------------------------------------------------------

# On NFS or GPFS (COCOA_NFS_INSTALL=1), project_build.sh builds every
# enabled project in one temporary folder in RAM (/dev/shm), then installs
# the finished libraries. It runs in a new bash without profile or rc files,
# so its traps and variables stay out of this shell. Its exit status selects
# what happens here.
#   0      the libraries are installed, so the loop below is skipped
#   99     the RAM build cannot run here or failed before any compiler ran.
#          The helper prints why, a warning follows, and the loop below
#          builds each project in its own folder.
#   other  a build or a check failed, so this script stops with an error
# In the elif, "$?" is the exit status of the helper, the command of the if.
if [ "${COCOA_NFS_INSTALL:-}" = 1 ]; then
  if bash --noprofile --norc -c 'source "$1" && project_build' \
    bash "${ROOTDIR:?}/installation_scripts/project_build.sh"; then
    unset_all || return 1
    return 0
  elif [ "$?" -ne 99 ]; then
    error "${EC32:?} (project_build.sh)"
    return 1
  else
    warning "RAM staging unavailable. Building in each project folder."
  fi
fi

for TMP in $(find "${ROOTDIR:?}/projects" -mindepth 1 -maxdepth 1 -type d ! -name 'example'); do

  TMP2=$(echo "${TMP:?}" | sed -E "s@${ROOTDIR:?}/projects/@@")

  FOLDER="${ROOTDIR:?}/projects/${TMP2:?}/scripts"

  if [ ! -d "${FOLDER:?}" ]; then
    
    warning "${EC31:?} (${FOLDER:?})" || cd "${ROOTDIR:?}" || { unset_all; return 1; }
  
  else

    FILE="${FOLDER:?}/compile_${TMP2:?}.sh"

    if [ -f "${FILE:?}" ]; then
      (
        export LD_LIBRARY_PATH=${CONDA_PREFIX:?}/lib:$LD_LIBRARY_PATH && \
        export LD_LIBRARY_PATH=${ROOTDIR:?}/.local/lib:$LD_LIBRARY_PATH && \
        source "${FILE:?}" 
      ) || { error "${EC32:?} (${FILE:?})"; return 1; }
    fi

  fi

done

# ------------------------------------------------------------------------------

cdfolder "${ROOTDIR:?}" || return 1;

# ---------------------------------------------------------------------------

unset_all || return 1;

# ------------------------------------------------------------------------------
# ------------------------------------------------------------------------------
# ------------------------------------------------------------------------------
