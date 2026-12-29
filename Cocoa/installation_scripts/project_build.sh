#!/bin/bash
# ------------------------------------------------------------------------------
# BUILD THE COSMOLIKE PROJECTS IN RAM
# ------------------------------------------------------------------------------
# On NFS or GPFS, compile_all_projects.sh sources this file in a new bash and
# calls project_build. It builds every enabled project in one temporary
# folder in /dev/shm, then installs the finished libraries.
#   return 0   libraries installed, or no project enabled
#   return 99  the RAM build cannot run here, so the caller builds each
#              project in its own folder
#   other      a build or a check failed (128 + signal number after a signal)
# Python runs only to check its prefix, to find the NumPy and pybind11
# headers, and to load each finished library once.
# ------------------------------------------------------------------------------

# ------------------------------------------------------------------------------
# ------------------------------ CLEANUP ---------------------------------------
# ------------------------------------------------------------------------------

# stop_workers: send TERM and CONT to the process group of each worker, wait
# up to 3 s, then KILL a group that is still there. CONT wakes a stopped
# worker, so that it can act on TERM.
stop_workers () {
  local PID I
  for PID in ${PIDS[@]+"${PIDS[@]}"}; do
    [[ -n "$PID" ]] || continue
    kill -TERM -- "-$PID" 2>/dev/null || continue
    kill -CONT -- "-$PID" 2>/dev/null || :
    for (( I=0; I<30; I++ )); do
      kill -0 -- "-$PID" 2>/dev/null || break
      sleep 0.1
    done
    if [ "$I" = 30 ]; then
      kill -KILL -- "-$PID" 2>/dev/null || :
    fi
    wait "$PID" 2>/dev/null || :
  done
  PIDS=()
}

# cleanup (EXIT trap): stop the workers, then remove the hidden library copies
# and the build folder. A forced kill (SIGKILL) skips it.
cleanup () {
  local FILE
  trap '' INT TERM HUP
  stop_workers
  for FILE in ${PENDING[@]+"${PENDING[@]}"}; do
    if [ -n "$FILE" ]; then
      rm -f -- "${FILE:?}" || echo "Could not remove $FILE" >&2
    fi
  done
  if [[ -n "${WORK:-}" && -O "$WORK" && ! -L "$WORK" ]]; then
    rm -rf -- "${WORK:?}" || echo "Could not remove $WORK" >&2
  fi
}

# interrupt (TERM, HUP and INT traps): keep the exit status in STOP and stop
# the workers. cleanup then runs when the shell exits.
interrupt () {
  trap '' INT TERM HUP
  STOP=$1
  stop_workers
}

# wait_workers: wait for every worker. Returns 1 when one failed or when a
# signal arrived (STOP is no longer 0).
wait_workers () {
  local PID I RC=0
  for (( I=0; I<${#PIDS[@]}; I++ )); do
    PID=${PIDS[I]}
    wait "$PID" || RC=1
    [ "$STOP" = 0 ] || return 1
    PIDS[I]=""
  done
  PIDS=()
  return "$RC"
}

# ------------------------------------------------------------------------------
# ---------------------------- BEFORE THE BUILD --------------------------------
# ------------------------------------------------------------------------------

# enough_memory: /dev/shm must be a tmpfs with 1 GiB + 64 MiB free, also
# inside every cgroup v2 memory limit above this shell (cgroup_memory).
enough_memory () {
  local REQUIRED=$(( (1024 + 64) * 1024 * 1024 ))
  [[ -d /dev/shm && ! -L /dev/shm && -w /dev/shm ]] || return 1
  awk '$5=="/dev/shm" {for(i=7;i<=NF;i++) if($i=="-") type=$(i+1)}
       END {exit type!="tmpfs"}' /proc/self/mountinfo || return 1
  df -Pk /dev/shm | awk -v min="$REQUIRED" 'NR==2 {free=$4*1024}
       END {exit free<min}' || return 1
  cgroup_memory /sys/fs/cgroup /proc/self/cgroup "$REQUIRED"
}

# cgroup_memory ROOT MEMBERSHIP BYTES: walk from the cgroup v2 group named in
# MEMBERSHIP (/proc/self/cgroup) up to ROOT (/sys/fs/cgroup). Each group with
# a numeric memory.max must leave BYTES. Clean file cache (inactive_file +
# active_file - file_dirty - file_writeback) counts as free, and a malformed
# memory.stat gives no credit.
cgroup_memory () {
  local ROOT=$1 MEMBERSHIP=$2 REQUIRED=$3 GROUP LIMIT USED CLEAN
  GROUP=$(sed -n 's/^0:://p' "$MEMBERSHIP") || return 1
  [ -n "$GROUP" ] || return 0
  [[ "/$GROUP/" != */../* ]] || GROUP=/
  GROUP="$ROOT${GROUP%/}"
  while [[ "$GROUP/" == "$ROOT/"* ]]; do
    if [[ -r "$GROUP/memory.max" && -r "$GROUP/memory.current" ]]; then
      LIMIT=$(< "$GROUP/memory.max")
      if [[ "$LIMIT" =~ ^[0-9]+$ ]]; then
        USED=$(< "$GROUP/memory.current")
        [[ "$USED" =~ ^[0-9]+$ ]] || return 1
        CLEAN=0
        if [ -r "$GROUP/memory.stat" ]; then
          CLEAN=$(LC_ALL=C awk '
            NF != 2 || $2 !~ /^[0-9]+$/ {bad=1}
            $1=="inactive_file" || $1=="active_file" {n+=$2}
            $1=="file_dirty" || $1=="file_writeback" {n-=$2}
            END {printf "%.0f", ((bad || n < 0) ? 0 : n)}' "$GROUP/memory.stat") || CLEAN=0
        fi
        (( CLEAN <= USED )) || CLEAN=$USED
        (( LIMIT - USED + CLEAN >= REQUIRED )) || return 1
      fi
    fi
    [ "$GROUP" != "$ROOT" ] || break
    GROUP=${GROUP%/*}
  done
}

# check_output FILE: the installed library must not be a link, nor sit in a
# linked folder, and must be a regular file when it exists.
check_output () {
  local FILE=$1
  [[ ! -L "${FILE%/*}" && ! -L "$FILE" && ( ! -e "$FILE" || -f "$FILE" ) ]]
}

# select_projects: fill PROJECTS with the enabled projects, in the order of
# their folder names (desi before lsst_y1). A project unknown to this list
# or a renamed project folder (its *_NAME key) prints why and returns 99. An
# unsafe destination returns 1.
select_projects () {
  local FOLDER NAME KEY IGNORE OPTION FILE
  PROJECTS=()
  for FOLDER in "${ROOTDIR:?}"/projects/*; do
    [[ -d "$FOLDER" && ! -L "$FOLDER" ]] || continue
    NAME=${FOLDER##*/}
    [ -f "$FOLDER/scripts/compile_$NAME.sh" ] || continue
    case "$NAME" in
      example) continue ;;
      desy1xplanck) KEY=DESXPLANCK; OPTION=DESXPLANCK_GIT_NAME ;;
      lsst_y1|desi|lssty1xdesi|des_y3|des_y6|des_3pcf|roman_real|roman_fourier|roman_kl|des_cluster)
        # tr gives the upper case (bash 3.2 has no ${NAME^^})
        KEY=$(printf '%s' "$NAME" | tr '[:lower:]' '[:upper:]') || return 99
        OPTION="${KEY}_NAME"
        ;;
      *) echo "Unknown project folder $FOLDER" >&2; return 99 ;;
    esac
    IGNORE="IGNORE_COSMOLIKE_${KEY}_CODE"
    # ${!IGNORE} reads the variable whose name IGNORE holds, for example
    # IGNORE_COSMOLIKE_LSST_Y1_CODE
    [ -z "${!IGNORE:-}" ] || continue
    FILE="$FOLDER/interface/cosmolike_${NAME}_interface.so"
    check_output "$FILE" || { echo "Unsafe project destination $FILE" >&2; return 1; }
    if [ "${!OPTION:-$NAME}" != "$NAME" ]; then
      echo "Custom project folder $OPTION=${!OPTION}" >&2
      return 99
    fi
    PROJECTS+=("$NAME")
  done
}

# ------------------------------------------------------------------------------
# ------------------------- COPY THE BUILD INPUTS -------------------------------
# ------------------------------------------------------------------------------

# copy_tree FROM TO: copy the build inputs below FROM into TO with tar. The
# file names are dealt into WORKERS lists, and one tar per list runs at once.
# The folders .git, .build, __pycache__ and *.dSYM and the files *.o, *.d,
# *.so, *.dylib and *.pyc are left out. A folder such as local.d is copied.
# Each tar file is removed once it is extracted. A copied link must end at a
# file inside TO, or the copy fails.
copy_tree () {
  local FROM=$1 TO=$2 FILE I N=0 COUNT=0 LINK RESULT
  local PARTS=$WORK/lists
  mkdir -p "$TO" "$PARTS" || return 1
  (
    cd -P "$FROM" || return 1
    find . -type d \( -name .git -o -name .build -o -name __pycache__ \
      -o -name '*.dSYM' \) -prune -o ! -type d ! \( -name '*.so' -o -name '*.dylib' \
      -o -name '*.o' -o -name '*.d' -o -name '*.pyc' \) -print0
  ) > "$PARTS/files" || return 1
  # -print0 above and read -d '' here end each name with \0, so names with
  # spaces stay whole. COUNT % WORKERS deals them into list0, list1, ...
  while IFS= read -r -d '' FILE; do
    printf '%s\0' "$FILE" >> "$PARTS/list$N" || return 1
    COUNT=$((COUNT + 1))
    N=$((COUNT % WORKERS))
  done < "$PARTS/files"
  [ "$STOP" = 0 ] || return 1
  # set -m gives each tar its own process group, so stop_workers can stop it
  set -m || return 1
  for (( I=0; I<WORKERS && I<COUNT; I++ )); do
    tar -C "$FROM" -cf "$PARTS/$I.tar" --no-recursion --null -T "$PARTS/list$I" &
    PIDS+=("$!")
  done
  set +m
  wait_workers || return 1
  for (( I=0; I<WORKERS && I<COUNT; I++ )); do
    tar -xf "$PARTS/$I.tar" -C "$TO" || return 1
    rm -f -- "${PARTS:?}/$I.tar" || return 1
  done
  # every link in the copy must point to a file inside the copy
  find "$TO" ! -type d ! -type f -print0 > "$PARTS/links" || return 1
  while IFS= read -r -d '' LINK; do
    if [[ ! -L "$LINK" || ! -f "$LINK" ]] || ! RESULT=$(realpath -e "$LINK") ||
       [[ "$RESULT" != "$TO/"* ]]; then
      echo "Unsafe or broken header link $FROM/${LINK#"$TO"/}" >&2
      return 1
    fi
  done < "$PARTS/links"
  rm -rf -- "${PARTS:?}" || return 1
  echo "Staged $COUNT files from $FROM"
}

# copy_core: copy cosmolike, cfastpt and log.c of the core folder
# (COSMOLIKE_NAME, cosmolike_core by default) under the name cosmolike_core,
# with the links of an installed Cocoa and a link of the custom name. Also
# copy the BiHalofit headers, SIMDe and libspdlog.a, which a project
# Makefile names below ROOTDIR.
copy_core () {
  local CODE="$ROOTDIR/external_modules/code" DEST="$WORK/external_modules/code"
  local FOLDER=${COSMOLIKE_NAME:-cosmolike_core} NAME HEADER
  local TARGET="$DEST/cosmolike_core"
  [[ "$FOLDER" =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.+-]*$ ]] ||
    { echo "Unsupported core folder $FOLDER" >&2; return 1; }
  for NAME in cosmolike cfastpt log.c; do
    [[ "$CODE/$NAME" -ef "$CODE/$FOLDER/$NAME" ]] ||
      { echo "Check the link from $CODE/$NAME to $FOLDER/$NAME" >&2; return 1; }
    copy_tree "$CODE/$FOLDER/$NAME" "$TARGET/$NAME" || return 1
    ln -s "cosmolike_core/$NAME" "$DEST/$NAME" || return 1
  done
  if [ "$FOLDER" != cosmolike_core ]; then
    ln -s cosmolike_core "$DEST/$FOLDER" || return 1
  fi
  mkdir -p "$TARGET/theory/bihalofit" "$WORK/.local/lib" || return 1
  for HEADER in "$CODE/$FOLDER"/theory/bihalofit/*.h; do
    [ -f "$HEADER" ] || continue
    cp "$HEADER" "$TARGET/theory/bihalofit/" || return 1
  done
  copy_tree "$CODE/simde/simde" "$DEST/simde/simde" || return 1
  if [ -f "$ROOTDIR/.local/lib/libspdlog.a" ]; then
    cp "$ROOTDIR/.local/lib/libspdlog.a" "$WORK/.local/lib/" || return 1
  fi
}

# ------------------------------------------------------------------------------
# ------------------- COMPILER AND MAKEFILE INCLUDE PATHS ----------------------
# ------------------------------------------------------------------------------

# add_include OLD NEW: record an include folder (ORIGINAL), its resolved path
# (RESOLVED) and its copy (STAGED). These paths go into Make rules, so only
# letters, digits and /._+- are allowed.
add_include () {
  local OLD=$1 NEW=$2 REAL
  [[ "$OLD" =~ ^/[-a-zA-Z0-9_./+]+$ ]] ||
    { echo "Unsupported include folder $OLD" >&2; return 1; }
  REAL=$(realpath -e "$OLD") || return 1
  [[ "$REAL" =~ ^/[-a-zA-Z0-9_./+]+$ ]] ||
    { echo "Unsupported include folder $REAL" >&2; return 1; }
  ORIGINAL+=("$OLD")
  RESOLVED+=("$REAL")
  STAGED+=("$NEW")
}

# compiler_paths DRIVER LANG [FLAGS]: print, in order and resolved, the folders
# where the compiler looks for #include <...> files.
compiler_paths () {
  local COMPILER=$1 LANGOPT=$2 PATHNAME REAL
  shift 2
  LC_ALL=C timeout -k 3 90 "$COMPILER" -E -v -x "$LANGOPT" "$@" - \
    </dev/null >/dev/null 2>"$WORK/probe" ||
    { echo "Cannot read the $LANGOPT include paths of $COMPILER" >&2; return 1; }
  awk '/^#include <...> search starts here:/ {inside=1; next}
       /^End of search list\./ {if (inside) done=1; inside=0}
       inside {sub(/^[ \t]+/,""); print}
       END {exit !done}' "$WORK/probe" > "$WORK/paths" ||
    { echo "No $LANGOPT include list from $COMPILER" >&2; return 1; }
  while IFS= read -r PATHNAME; do
    REAL=$(realpath -e "$PATHNAME") || return 1
    printf '%s\n' "$REAL"
  done < "$WORK/paths"
}

# system_headers: when both compilers and all their built-in include folders
# lie in Conda, add those folders to the copy (SYSTEM=1). Otherwise the build
# reads them where they are installed (SYSTEM=0).
system_headers () {
  local LANGOPT DRIVER REAL PREFIX PATHNAME I FOUND
  PREFIX=$(realpath -e "$CONDA_PREFIX") || return 1
  SYSTEM=0
  for LANGOPT in c c++; do
    DRIVER=${C_COMPILER:-}
    [ "$LANGOPT" = c ] || DRIVER=${CXX_COMPILER:-}
    [[ -f "$DRIVER" ]] || return 0
    REAL=$(realpath -e "$DRIVER") || return 1
    [[ "$REAL" == "$PREFIX/"* ]] || return 0
    (
      unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH
      compiler_paths "$DRIVER" "$LANGOPT"
    ) >"$WORK/default-$LANGOPT" || return 1
    [ -s "$WORK/default-$LANGOPT" ] || return 0
    while IFS= read -r PATHNAME; do
      [[ "$PATHNAME" == "$PREFIX/"* ]] || return 0
    done < "$WORK/default-$LANGOPT"
    compiler_paths "$DRIVER" "$LANGOPT" >"$WORK/original-$LANGOPT" || return 1
  done
  LC_ALL=C sort -u "$WORK/default-c" "$WORK/default-c++" >"$WORK/includes" || return 1
  while IFS= read -r PATHNAME; do
    FOUND=0
    for (( I=0; I<${#ORIGINAL[@]}; I++ )); do
      if [[ "$PATHNAME/" == "${RESOLVED[I]}/"* ]]; then
        FOUND=1
        break
      fi
    done
    [ "$FOUND" = 1 ] || add_include "$PATHNAME" "$WORK/conda/${PATHNAME#"$PREFIX"/}" || return 1
  done < "$WORK/includes"
  SYSTEM=1
}

# set_include_paths: point CPATH, C_INCLUDE_PATH, CPLUS_INCLUDE_PATH and
# GLOBAL_PACKAGES_INCLUDE at the copies. With SYSTEM=1, also list the copied
# built-in folders, and check that the compiler with -nostdinc searches them
# in its original order.
set_include_paths () {
  local I NAME OLD NEW VALUE LANGOPT DRIVER PATHNAME
  for NAME in CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH GLOBAL_PACKAGES_INCLUDE; do
    [[ -n "${!NAME:-}" ]] || continue
    VALUE=${!NAME}
    for (( I=0; I<${#ORIGINAL[@]}; I++ )); do
      NEW=${STAGED[I]}
      for OLD in "${ORIGINAL[I]}" "${RESOLVED[I]}"; do
        # ${VALUE//old/new} replaces every occurrence of old in VALUE
        VALUE=${VALUE//"$OLD"/"$NEW"}
      done
    done
    export "$NAME=$VALUE"
  done
  [ "$SYSTEM" = 1 ] || return 0
  for LANGOPT in c c++; do
    if [ "$LANGOPT" = c ]; then
      DRIVER=$C_COMPILER
      NAME=C_INCLUDE_PATH
    else
      DRIVER=$CXX_COMPILER
      NAME=CPLUS_INCLUDE_PATH
    fi
    VALUE=${!NAME:-}
    while IFS= read -r PATHNAME; do
      for (( I=0; I<${#ORIGINAL[@]}; I++ )); do
        OLD=${RESOLVED[I]}
        if [[ "$PATHNAME/" == "$OLD/"* ]]; then
          VALUE="${VALUE:+$VALUE:}${STAGED[I]}${PATHNAME#"$OLD"}"
          break
        fi
      done
    done < "$WORK/default-$LANGOPT"
    export "$NAME=$VALUE"
    compiler_paths "$DRIVER" "$LANGOPT" -nostdinc >"$WORK/staged" || return 1
    while IFS= read -r PATHNAME; do
      for (( I=0; I<${#ORIGINAL[@]}; I++ )); do
        NEW=${STAGED[I]}
        if [[ "$PATHNAME/" == "$NEW/"* ]]; then
          PATHNAME="${RESOLVED[I]}${PATHNAME#"$NEW"}"
          break
        fi
      done
      printf '%s\n' "$PATHNAME"
    done < "$WORK/staged" >"$WORK/restored" || return 1
    [[ "$(< "$WORK/restored")" = "$(< "$WORK/original-$LANGOPT")" ]] ||
      { echo "The $LANGOPT include order changed for $DRIVER" >&2; return 1; }
  done
}

# make_paths: print the rules of staged-paths.mk. They swap each installed
# include folder for its copy in CPPFLAGS, CFLAGS and CXXFLAGS, map stored
# file names back (-ffile-prefix-map), and keep LDFLAGS and the run-time
# library path on the installed .local/lib.
make_paths () {
  local I KEY OLD NEW
  for KEY in CPPFLAGS CFLAGS CXXFLAGS; do
    for (( I=0; I<${#ORIGINAL[@]}; I++ )); do
      NEW=${STAGED[I]}
      for OLD in "${ORIGINAL[I]}" "${RESOLVED[I]}"; do
        printf 'override %s := $(subst %s,%s,$(%s))\n' "$KEY" "$OLD" "$NEW" "$KEY"
        [[ "${ORIGINAL[I]}" != "${RESOLVED[I]}" ]] || break
      done
    done
  done
  for KEY in CFLAGS CXXFLAGS; do
    if [ "$SYSTEM" = 1 ]; then
      printf 'override %s += -nostdinc\n' "$KEY"
    fi
    printf 'override %s += -ffile-prefix-map=%s=%s\n' "$KEY" "$WORK" "$ROOTDIR"
    for (( I=0; I<${#ORIGINAL[@]}; I++ )); do
      printf 'override %s += -ffile-prefix-map=%s=%s\n' "$KEY" "${STAGED[I]}" "${ORIGINAL[I]}"
    done
  done
  printf 'override LDFLAGS := $(subst %s/.local/lib,%s/.local/lib,$(LDFLAGS))\n' \
    "$WORK" "$ROOTDIR"
}

# copy_project NAME: copy the interface folder and the compile script of one
# project. Its MakefileCosmolike moves to ../project.mk, and a new
# MakefileCosmolike includes it and then staged-paths.mk.
copy_project () {
  local NAME=$1 FOLDER="$ROOTDIR/projects/$1" TARGET="$WORK/projects/$1"
  copy_tree "$FOLDER/interface" "$TARGET/interface" || return 1
  mv "$TARGET/interface/MakefileCosmolike" "$TARGET/project.mk" || return 1
  {
    printf 'override PYTHON := %s/.local/bin/python\n' "$ROOTDIR"
    echo 'include ../project.mk'
    printf 'include %s/staged-paths.mk\n' "$WORK"
  } > "$TARGET/interface/MakefileCosmolike" || return 1
  cp "$FOLDER/scripts/compile_$NAME.sh" "$TARGET/" || return 1
}

# ------------------------------------------------------------------------------
# -------------------- BUILD AND INSTALL EACH LIBRARY --------------------------
# ------------------------------------------------------------------------------

# stage_projects NUMPY PYBIND: copy every input before any compiler runs. A
# failure here makes build_projects return 99, the ordinary build.
stage_projects () {
  local I NAME
  [[ "$ROOTDIR" =~ ^/[-a-zA-Z0-9_./+]+$ && "$WORK" =~ ^/[-a-zA-Z0-9_./+]+$ ]] ||
    { echo "Check the Make paths $ROOTDIR and $WORK" >&2; return 1; }
  mkdir -p "$WORK/tmp" "$WORK/installation_scripts" || return 1
  cp "$ROOTDIR/installation_scripts/flags_check.sh" "$WORK/installation_scripts/" || return 1
  export TMPDIR="$WORK/tmp" TMP="$WORK/tmp" TEMP="$WORK/tmp"
  ORIGINAL=()
  RESOLVED=()
  STAGED=()
  add_include "$ROOTDIR/.local/include" "$WORK/.local/include" || return 1
  add_include "$CONDA_PREFIX/include" "$WORK/conda/include" || return 1
  add_include "$1" "$WORK/numpy/include" || return 1
  add_include "$2" "$WORK/pybind/include" || return 1
  system_headers || return 1
  copy_core || return 1
  for (( I=0; I<${#ORIGINAL[@]}; I++ )); do
    copy_tree "${ORIGINAL[I]}" "${STAGED[I]}" || return 1
  done
  set_include_paths || return 1
  make_paths > "$WORK/staged-paths.mk" || return 1
  for NAME in "${PROJECTS[@]}"; do
    copy_project "$NAME" || return 1
  done
}

# compile_project NAME: run the compile script of the project in its own
# process group, with ROOTDIR naming the build folder. Then copy the library
# beside its destination as a hidden file and compare SHA-256 digests.
compile_project () {
  local FOLDER="$WORK/projects/$1" FILE="cosmolike_${1}_interface.so"
  local FROM TO PENDING_FILE SRC DST

  set -m || return 1
  (
    unset COCOA_NFS_INSTALL PYTHONPYCACHEPREFIX CDPATH
    export LD_LIBRARY_PATH="$ROOTDIR/.local/lib:$CONDA_PREFIX/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export PATH="$ROOTDIR/.local/bin:$PATH"
    # --functions-only defines ptop, pbottom and the other helpers of the script
    source "$ROOTDIR/installation_scripts/flags_derived.sh" --functions-only || return 1
    export ROOTDIR="$WORK"
    cd "$WORK" || return 1
    source "$FOLDER/compile_$1.sh"
  ) &
  PIDS=("$!")
  set +m
  wait_workers || { echo "Could not compile $FILE" >&2; return 1; }
  FROM="$FOLDER/interface/$FILE"
  TO="$ROOTDIR/projects/$1/interface/$FILE"
  [[ -f "$FROM" && ! -L "$FROM" && -s "$FROM" ]] ||
    { echo "Expected a nonempty library at $FROM" >&2; return 1; }
  check_output "$TO" || { echo "Unsafe library destination $TO" >&2; return 1; }
  SRC=$(sha256sum "$FROM") || return 1
  PENDING_FILE=$(mktemp "${TO%/*}/.$FILE-XXXXXXXX") || return 1
  PENDING+=("$PENDING_FILE")
  TARGETS+=("$TO")
  cp "$FROM" "$PENDING_FILE" || return 1
  chmod --reference="$FROM" "$PENDING_FILE" || return 1
  sync -d "$PENDING_FILE" || return 1
  DST=$(sha256sum "$PENDING_FILE") || return 1
  [[ "${SRC%% *}" = "${DST%% *}" ]] ||
    { echo "Checksum mismatch on the copy of $FILE" >&2; return 1; }
  rm -rf -- "${FOLDER:?}" || return 1
}

# install_projects: build every project, remove the build folder, load each
# copy with the installed Python, then rename each copy over its library.
# Each rename replaces one library, not the whole set at once.
install_projects () {
  local NAME I MODULE
  for NAME in "${PROJECTS[@]}"; do
    [ "$STOP" = 0 ] && compile_project "$NAME" || return 1
  done
  rm -rf -- "${WORK:?}" || return 1
  WORK=""
  export TMPDIR="$OLD_TMPDIR" TMP="$OLD_TMPDIR" TEMP="$OLD_TMPDIR"
  for (( I=0; I<${#PENDING[@]}; I++ )); do
    [ "$STOP" = 0 ] || return 1
    MODULE="PyInit_cosmolike_${PROJECTS[I]}_interface"
    # ctypes.PyDLL loads the copy as an import would, then the entry point is
    # looked up. The load runs as a worker, so a signal can stop it.
    set -m || return 1
    timeout -k 3 600 "$ROOTDIR/.local/bin/python" -IB -c \
      'import ctypes, sys; getattr(ctypes.PyDLL(sys.argv[1]), sys.argv[2])' \
      "${PENDING[I]}" "$MODULE" &
    PIDS=("$!")
    set +m
    wait_workers || { echo "Could not load ${TARGETS[I]}" >&2; return 1; }
  done
  for (( I=0; I<${#PENDING[@]}; I++ )); do
    [ "$STOP" = 0 ] || return 1
    check_output "${TARGETS[I]}" ||
      { echo "Unsafe library destination ${TARGETS[I]}" >&2; return 1; }
    mv -fT -- "${PENDING[I]}" "${TARGETS[I]}" || return 1
    PUBLISHING=1
    PENDING[I]=""
    echo "Installed ${TARGETS[I]}"
  done
}

# build_projects SCRATCH NUMPY PYBIND: make the build folder in SCRATCH and
# set the traps. A failure while copying returns 99, a failed build or check
# returns 1, and a signal returns 128 + its number.
build_projects () {
  local SCRATCH=$1 NUMPY=$2 PYBIND=$3
  # a write to /dev/tty from a background process group must not stop the
  # build, also under stty tostop. Every worker inherits the ignored TTOU.
  trap '' TTOU
  [ -n "${CONDA_PREFIX:-}" ] || { echo "CONDA_PREFIX is unset" >&2; return 99; }
  select_projects || return $?
  [ "${#PROJECTS[@]}" -gt 0 ] || return 0
  PIDS=()
  TARGETS=()
  PENDING=()
  STOP=0
  PUBLISHING=0
  OLD_TMPDIR=${TMPDIR:-/tmp}
  WORK=$(mktemp -d "${SCRATCH:?}/cocoa-build-XXXXXXXX") || return 99
  trap cleanup EXIT
  trap 'interrupt 143' TERM
  trap 'interrupt 129' HUP
  trap 'interrupt 130' INT
  [[ -d "$WORK" && -O "$WORK" && ! -L "$WORK" ]] || return 1
  export PYTHONDONTWRITEBYTECODE=1
  unset CDPATH PYTHONPYCACHEPREFIX
  # MNT sets make -j and the number of tar workers (at most 8). A value that
  # is not a positive whole number counts as 1.
  [[ "${MNT:-}" =~ ^[1-9][0-9]*$ ]] || MNT=1
  export MNT
  WORKERS=$MNT
  (( WORKERS <= 8 )) || WORKERS=8
  if ! stage_projects "$NUMPY" "$PYBIND"; then
    [ "$STOP" = 0 ] || return "$STOP"
    echo "Could not stage project inputs in RAM." >&2
    return 99
  fi
  if ! install_projects; then
    [ "$STOP" = 0 ] || return "$STOP"
    if [ "$PUBLISHING" = 0 ]; then
      echo "RAM build failed. The previous libraries were kept and do not contain your changes." >&2
    else
      echo "RAM build failed while replacing libraries. Check the project folders." >&2
    fi
    return 1
  fi
  return 0
}

# project_build: the entry point. Returns 99 outside Linux NFS or GPFS,
# without enough space in /dev/shm, without CONDA_PREFIX, or without NumPy
# and pybind11. PYTHON3 must be the .local Python of this checkout.
project_build () {
  local INCLUDES PREFIX NUMPY PYBIND
  [[ "${OSTYPE:-}" == linux* && "${COCOA_NFS_INSTALL:-}" == 1 ]] || return 99
  enough_memory || { echo "Insufficient space in /dev/shm." >&2; return 99; }
  [ -n "${CONDA_PREFIX:-}" ] || { echo "CONDA_PREFIX is unset" >&2; return 99; }
  PREFIX=$("${PYTHON3:?}" -IB -c 'import sys; print(sys.prefix)') || return 1
  [[ "$PREFIX" -ef "$ROOTDIR/.local" ]] ||
    { echo "Expected Python from $ROOTDIR/.local, found $PREFIX" >&2; return 1; }
  INCLUDES=$("$PYTHON3" -IB -c \
    'import numpy, pybind11; print(numpy.get_include()); print(pybind11.get_include())') || return 99
  NUMPY=${INCLUDES%%$'\n'*}
  PYBIND=${INCLUDES#*$'\n'}
  echo "CoCoA is building project libraries in RAM."
  build_projects /dev/shm "$NUMPY" "$PYBIND"
}
