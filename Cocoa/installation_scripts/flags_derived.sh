#!/bin/bash
# ------------------------------------------------------------------------------
# flags_derived.sh: derive the internal keys from the user-facing ones: the
# OVERWRITE_EXISTING_ALL_PACKAGES cascade, PYTHON3/PIP3, the EC<N> error-
# message catalog, and similar bookkeeping.
#
# Slurm jobs inherit the exported variables. Source this file with
# --functions-only to load the Bash helpers without changing those values.
# ------------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# ---------------------------- GLOBAL FUNCTIONS ------------------------------
# ----------------------------------------------------------------------------

ptop() {
  echo -e "\033[1;34m  ${1} \033[0m"
}

pbottom() {
  echo -e "\033[1;34m  \033[4m${1} DONE\033[0m"
}

ptop2() {
  echo -e "\033[1;44m${1} \033[0m"
}

pbottom2() {
  echo -e "\033[1;44m\033[4m${1} DONE\033[0m"
}

pfail() {
  echo -e \
  "\033[0;31m       ERROR ENV VARIABLE ${1:-"empty arg"} NOT DEFINED \033[0m"
}

pwarning() {
  echo -e \
  "\033[0;33m       WARNING: ${1:-"empty arg"} \033[0m"
}

cdroot() {
  cd "${ROOTDIR:?}" 2>"/dev/null" || { echo -e \
    "\033[0;31m\t\t CD ROOTDIR (${ROOTDIR}) FAILED \033[0m"; return 1; }
}

fail_script_msg () {
  local MSG="\033[0;31m        (${1:-"empty arg"}) we cannot run \033[3m"
  local MSG2="\033[0m"
  echo -e "${MSG} ${2:-"empty arg"} ${MSG2}"
}

warning_script_msg () {
  local MSG="\033[0;31m        (${1:-"empty arg"}) warning: \033[3m"
  local MSG2="\033[0m"
  echo -e "${MSG} ${2:-"empty arg"} ${MSG2}"
}

# cocoa_prepare_bytecode: on NFS or GPFS only. In a Slurm step, prepares
# /dev/shm/cocoa-pyc-<uid>-<job id>-<path key> on every node of the job and
# exports PYTHONPYCACHEPREFIX; elsewhere, or when a node fails, exports
# PYTHONDONTWRITEBYTECODE=1. No .pyc writes outside those folders. Workers
# may fill missing entries on first import. Ranks need the exported
# variable: a launcher that filters the environment must forward it.
cocoa_prepare_bytecode() {
  [[ "${COCOA_NFS_INSTALL:-}" == 1 ]] || return 0
  local dir nodes driver python existing cleanup step creator status key host
  export PYTHONDONTWRITEBYTECODE=1
  if [[ -n "${PYTHONPYCACHEPREFIX:-}" && "$PYTHONPYCACHEPREFIX" != /dev/shm/cocoa-pyc-* ]]; then
    echo "Using CoCoA's private cache policy while this NFS or GPFS checkout is active." >&2
  fi
  unset PYTHONPYCACHEPREFIX
  [[ "${SLURM_JOB_ID:-}" =~ ^[0-9]+$ && -n "${SLURMD_NODENAME:-}" ]] || return 0
  host=$(uname -n) || return 0
  if [[ "${SLURMD_NODENAME%%.*}" != "${host%%.*}" ]]; then
    echo "Slurm node name differs from this host. Python bytecode writes are disabled." >&2
    return 0
  fi
  step="${SLURM_STEP_ID:-batch}"
  # Slurm gives the batch shell a special step id; these values mean batch.
  case "$step" in
    -5|4294967291|4294967294) step=batch ;;
  esac
  nodes="${SLURM_JOB_NUM_NODES:-1}"
  [[ "$nodes" =~ ^[1-9][0-9]*$ ]] || return 0
  python="${ROOTDIR:?}/.local/bin/python3"
  driver="${ROOTDIR}/installation_scripts/dependency_cache.py"
  # path key = first 16 hex digits of the SHA-256 of the .local path, the
  # same key as job_directory() in dependency_cache.py: two installations
  # used in one job get separate folders.
  key=$(printf %s "${ROOTDIR}/.local" | sha256sum) || return 0
  dir="/dev/shm/cocoa-pyc-${UID}-${SLURM_JOB_ID}-${key:0:16}"
  local -a launch
  launch=("$python" -IB "$driver")
  if [[ "$nodes" -gt 1 ]]; then
    if [[ "$step" != batch || -n "${OMPI_COMM_WORLD_RANK:-}" ]]; then
      echo "Prepare CoCoA in the batch shell before launching the ranks. Bytecode writes disabled." >&2
      return 0
    fi
    if ! command -v srun >/dev/null; then
      echo "Slurm's srun is unavailable. Python bytecode writes are disabled." >&2
      return 0
    fi
    launch=(srun --nodes="$nodes" --ntasks="$nodes" --ntasks-per-node=1 --cpus-per-task=1
            --exact --immediate=20 --cpu-bind=threads --export=ALL "${launch[@]}")
  fi
  # creator = a text unique to this shell (job id, process id, two random
  # numbers). stage records it in the folder, and only finish with the same
  # text removes the folder, so a second start in the job never cleans up
  # under the workers of the first.
  creator="${SLURM_JOB_ID}-${BASHPID:-$$}-$RANDOM-$RANDOM"
  if status=$("${launch[@]}" stage --creator "$creator") &&
      [[ -d "$dir" && ! -L "$dir" && -O "$dir" ]]; then
    export PYTHONPYCACHEPREFIX="$dir"
    unset PYTHONDONTWRITEBYTECODE
  else
    echo "No verified RAM cache on every node. Python will run without writing bytecode." >&2
  fi
  [[ -z "$status" ]] || printf '%s\n' "$status" >&2
  # Only a shell whose stage printed "ready" made the folder, so only that
  # shell installs the cleanup. A user's EXIT trap is never replaced: Cocoa
  # prints the cleanup command instead, to run after all workers finish.
  # A forced kill, a time limit or a cancellation can end the shell before
  # the trap runs, so the folder can stay in the node's memory.
  if [[ "$status" == *" ready "* && -z "${OMPI_COMM_WORLD_RANK:-}" ]]; then
    existing=$(trap -p EXIT)
    printf -v cleanup '%q ' "${launch[@]}" finish --creator "$creator"
    if [[ -z "$existing" ]]; then
      trap "$cleanup || echo 'Check the CoCoA RAM cache after this job' >&2" EXIT
    else
      echo "Keeping your EXIT trap. After all workers finish, clean $dir with:" >&2
      printf '%s\n' "$cleanup" >&2
    fi
  fi
  return 0
}

if [ "${1:-}" = "--functions-only" ]; then
  cocoa_prepare_bytecode || return 1
  return 0
fi

# ------------------------------------------------------------------------------
# If OVERWRITE_EXISTING_XXX_CODE=1, the setup_cocoa overwrites existing PACKAGES
# overwrite means: delete existing PACKAGE folder and install it again ---------
# these keys are only relevant if you run setup_cocoa multiple times -----------
# ------------------------------------------------------------------------------
export OVERWRITE_EXISTING_ALL_PACKAGES=1
export REDOWNLOAD_EXISTING_ALL_DATA=1
export OVERWRITE_EXISTING_PIP_PACKAGES=1
export OVERWRITE_EXISTING_CORE_PACKAGES=1
export OVERWRITE_EXISTING_COBAYA_CODE=1

if [ -n "${OVERWRITE_EXISTING_ALL_PACKAGES}" ]; then
  export OVERWRITE_EXISTING_COBAYA_CODE=1
  export OVERWRITE_EXISTING_CORE_PACKAGES=1
  export OVERWRITE_EXISTING_CAMB_CODE=1
  export OVERWRITE_EXISTING_MGCAMB_CODE=1
  export OVERWRITE_EXISTING_CLASS_CODE=1
  export OVERWRITE_EXISTING_HYREC_CODE=1
  export OVERWRITE_EXISTING_COSMOREC_CODE=1
  export OVERWRITE_EXISTING_POLYCHORD_CODE=1
  export OVERWRITE_EXISTING_VELOCILEPTORS_CODE=1
  export OVERWRITE_EXISTING_EE2_CODE=1
  export OVERWRITE_EXISTING_BAO_DATA=1
  export OVERWRITE_EXISTING_SIMONS_OBSERVATORY_CODE=1
  export OVERWRITE_EXISTING_FGSPECTRA_CODE=1
  export OVERWRITE_EXISTING_LIPOP_CMB_CODE=1
  export OVERWRITE_EXISTING_LIPOP_CMB_DATA=1
  export OVERWRITE_EXISTING_ACTDR4_CMB_CODE=1
  export OVERWRITE_EXISTING_ACTDR4_CMB_DATA=1
  export OVERWRITE_EXISTING_ACTDR6_CMB_CODE=1
  export OVERWRITE_EXISTING_ACTDR6_CMB_DATA=1
  export OVERWRITE_EXISTING_BICEP_CMB_DATA=1
  export OVERWRITE_EXISTING_CAMPSPEC_CMB_DATA=1
  export OVERWRITE_EXISTING_SPT3G_CMB_DATA=1
  export OVERWRITE_EXISTING_PLANCK_CMB_DATA=1
  export OVERWRITE_EXISTING_SIMONS_OBSERVATORY_CMB_DATA=1
  export OVERWRITE_EXISTING_SN_DATA=1
  export OVERWRITE_EXISTING_HOLICOW_DATA=1
  export OVERWRITE_EXISTING_COSMOPOWER_CODE=1
  export OVERWRITE_EXISTING_EMULTRF_CODE=1
  export OVERWRITE_EXISTING_DARK_EMULATOR_CODE=1
  export OVERWRITE_EXISTING_NAUTILUS_CODE=1
  export OVERWRITE_EXISTING_DERIVKIT_CODE=1
  export OVERWRITE_EXISTING_TENSIOMETER_CODE=1
  export OVERWRITE_EXISTING_TREECORR_CODE=1
  export OVERWRITE_EXISTING_GETDIST_CODE=1
  export OVERWRITE_EXISTING_FASTPT_CODE=1
  export OVERWRITE_EXISTING_AXION_HMCODE_CODE=1
  export OVERWRITE_EXISTING_AXIECAMB_CODE=1
  export OVERWRITE_EXISTING_PYSPK_CODE=1
  export OVERWRITE_EXISTING_BCEMU_CODE=1
  export OVERWRITE_EXISTING_FBRE_CODE=1
  export OVERWRITE_EXISTING_BACCOEMU_CODE=1
  export OVERWRITE_EXISTING_BFMT_CODE=1
fi

# ------------------------------------------------------------------------------

if [ -n "${REDOWNLOAD_EXISTING_ALL_DATA}" ]; then
  export REDOWNLOAD_EXISTING_CORE_PACKAGES=1
  export REDOWNLOAD_EXISTING_ACTDR6_CMB_DATA=1
  export REDOWNLOAD_EXISTING_LIPOP_CMB_DATA=1
  export REDOWNLOAD_EXISTING_SIMONS_OBSERVATORY_CMB_DATA=1
  export REDOWNLOAD_EXISTING_CAMPSPEC_CMB_DATA=1
  export OVERWRITE_EXISTING_EMULTRF_DATA=1
  export OVERWRITE_EXISTING_COSMOPOWER_DATA=1
fi

# ------------------------------------------------------------------------------

export COBAYA_PACKAGES_PATH=$ROOTDIR/external_modules

# ------------------------------------------------------------------------------

if [ -z "${IGNORE_CMAKE_INSTALLATION}" ]; then
    export CMAKE_ROOT=${ROOTDIR:?}/.local/bin/cmake
    export CMAKE=${ROOTDIR:?}/.local/bin/cmake
else
    export CMAKE=cmake
fi

# ------------------------------------------------------------------------------

if [ -n "${IGNORE_CPP_INSTALLATION}" ]; then
  export IGNORE_CPP_BOOST_INSTALLATION=1
  export IGNORE_CPP_ARMA_INSTALLATION=1
  export IGNORE_CPP_SPDLOG_INSTALLATION=1
  export IGNORE_CPP_CARMA_INSTALLATION=1
fi

# ------------------------------------------------------------------------------

if [ -n "${IGNORE_C_INSTALLATION}" ]; then
  export IGNORE_C_CFITSIO_INSTALLATION=1
  export IGNORE_C_FFTW_INSTALLATION=1
  export IGNORE_C_GSL_INSTALLATION=1
fi

# ------------------------------------------------------------------------------

if [ -n "${IGNORE_FORTRAN_INSTALLATION}" ]; then
  export IGNORE_FORTRAN_LAPACK_INSTALLATION=1
fi

# ------------------------------------------------------------------------------

if [ -n "${DEBUG_SKIP_FILE_DECOMPRESSION_SETUP_COCOA}" ]; then
  export SKIP_DECOMM_CORE_PACKAGES=1
  export SKIP_DECOMM_ACT=1
  export SKIP_DECOMM_SPT=1
  export SKIP_DECOMM_PLANCK=1
  export SKIP_DECOMM_BICEP=1
  export SKIP_DECOMM_STRONG_LENSING=1
  export SKIP_DECOMM_SN=1
  export SKIP_DECOMM_BAO=1
  export SKIP_DECOMM_SIMONS_OBSERVATORY=1
  export SKIP_DECOMM_CAMSPEC=1
  export SKIP_DECOMM_LIPOP=1
fi

# ------------------------------------------------------------------------------

if [ -n "${GLOBAL_PACKAGES_LOCATION}" ]; then
  export GLOBAL_PACKAGES_INCLUDE=$GLOBAL_PACKAGES_LOCATION/include
  export GLOBAL_PACKAGES_LIB=$GLOBAL_PACKAGES_LOCATION/lib
fi

# ------------------------------------------------------------------------------

# Linux df reports the mount type even when stat prints an unknown magic
# number for the filesystem. Never infer it from a folder's name.
cocoa_shared_filesystem() {
  case "${1:-}" in
    nfs|nfs4|gpfs) return 0 ;;
    *) return 1 ;;
  esac
}

# cocoa_detect_nfs_install: exports COCOA_NFS_INSTALL=1 and sets PIP3 to run
# pip through setup_pip.py when .local, or ROOTDIR before .local exists, is
# on nfs, nfs4 or gpfs. Any other type, a failed check and macOS keep plain
# pip.
cocoa_detect_nfs_install() {
  local destination="${ROOTDIR:?}" filesystem
  unset COCOA_NFS_INSTALL
  export PIP3="${PYTHON3:?} -m pip"
  [[ "${OSTYPE:-}" == linux* ]] || return 0
  if [[ -e "$destination/.local" || -L "$destination/.local" ]]; then
    destination="$destination/.local"
  fi
  if filesystem=$(LC_ALL=C df --output=fstype -- "$destination" 2>/dev/null); then
    filesystem=$(printf '%s\n' "$filesystem" | awk 'NR == 2 { print $1 }')
  fi
  if [[ -z "${filesystem:-}" ]]; then
    filesystem=$(LC_ALL=C stat -f -c %T -- "$destination" 2>/dev/null) || return 0
  fi
  if cocoa_shared_filesystem "$filesystem"; then
    export COCOA_NFS_INSTALL=1
    export PIP3="${PYTHON3:?} -B ${ROOTDIR:?}/installation_scripts/setup_pip.py"
  fi
  return 0
}

export PYTHON3="${ROOTDIR}/.local/bin/python3"
cocoa_detect_nfs_install
if [ "${COCOA_NFS_INSTALL:-}" = 1 ]; then
  # On NFS or GPFS, a plain rerun of setup keeps the installed pip groups;
  # setup_cocoa.sh --aggressive, --extreme or --purge reinstalls them.
  unset OVERWRITE_EXISTING_PIP_PACKAGES
fi
export COBAYA_PACKAGES_PATH=external_modules

# ------------------------------------------------------------------------------

if [ -n "${COSMOLIKE_DEBUG_MODE}" ]; then
    export SPDLOG_LEVEL=debug
else
    export SPDLOG_LEVEL=info
fi

# make -j uses MNT for parallel compiler jobs. Verbosity only selects
# where the output goes. OMP_NUM_THREADS controls the compiled code.
export MNT="${MAKE_NUM_THREADS:-1}"
[[ $MNT =~ ^[1-9][0-9]*$ ]] || MNT=1

if [ -z "${COCOA_OUTPUT_VERBOSE}" ]; then
  export OUT1="/dev/null"; export OUT2="/dev/null"
else
  # : = does nothing and immediately returns success (exit status 0).
  if { : > /dev/tty; } 2>/dev/null; then
    export OUT1=/dev/tty OUT2=/dev/tty
  else
    export OUT1=/dev/null OUT2=/dev/null
  fi
fi

# ----------------------------------------------------------------------------
# ------------------------------- ERROR CODES --------------------------------
# ----------------------------------------------------------------------------

export EC1="PYTHON SETUP CLEAN"

export EC2="MAKE CLEAN"

export EC3="PIP3 INSTALL"

export EC4="PYTHON3 SETUP.PY BUILD"

export EC5="PYTHON3 WAF CONFIGURE"

export EC6="PYTHON3 WAF INSTALL"

export EC7="MAKE ALL"

export EC8="MAKE"

export EC9="PYTHON3 SETUP INSTALL"

export EC10="MAKE INSTALL"

export EC11="CONFIGURE"

export EC12="CMAKE"

export EC13="PIP INSTALL"

export EC14="MKDIR BUILD FOLDER"

export EC15="GIT CLONE"

export EC16="GIT CHECKOUT"

export EC17="SHELL SCRIPT FILE PATCH FAILED"

export EC18="PYTHON3 WAF DISTCLEAN"

export EC19="BOOTSTRAP"

export EC20="MKDIR FOLDER"

export EC21="B2"

export EC22="SHELL SCRIPT"

export EC23="GIT RESET"

export EC24="WGET"

export EC25="TAR (DECOMPRESS)"

export EC26="UNZIP (DECOMPRESS)"

export EC27="GIT REPO NOT FOUND"

export EC28="LOGICAL ERROR: INCOMPATIBLE FLAGS ON"

export EC29="UNKNOWN FILE EXTENSION"

export EC30="MV FOLDER/FILE/SYMLINK"

export EC31="DIR DOES NOT EXIST"

export EC32="SHELL SCRIPT FAILED"

export EC33="UNLINK SYMLINK FAILED"

export EC34="SYMLINK CREATION FAILED"

export EC35="ECHO >> FILE FAILED"

export EC36="FILE DOES NOT EXIST"

export EC37="ENV VARIABLE NOT PROPERLY DEFINED"
# ------------------------------------------------------------------------------
# ------------------------------------------------------------------------------

# ------------------------------------------------------------------------------
# DEBUG THE COMPILATION OF PREREQUISITES PACKAGES. IF YOU NEED TO RUN ----------
# SETUP_COCOA_INSTALLATION_PACKAGES >1x AND WANT TO SKIP FILE DECOMPRESSION ----
# ------------------------------------------------------------------------------
#export DEBUG_SKIP_FILE_DECOMPRESSION_SETUP_COCOA=1

# ------------------------------------------------------------------------------
# -------- PACKAGE LOCATION (DEBUG/RARELY MODIFIED FLAGS) ----------------------
# ------------------------------------------------------------------------------
export COCOA_SPDLOG_DIR=spdlog/

export COCOA_CARMA_DIR=carma/

