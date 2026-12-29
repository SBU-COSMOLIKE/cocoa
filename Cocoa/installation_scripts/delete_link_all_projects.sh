#!/bin/bash
# ------------------------------------------------------------------------------
# delete_link_all_projects.sh: remove the project symlinks created by
# create_link_all_projects.sh.
#
# Sourced, never executed: use `return`, not `exit`, and unset everything
# defined here before returning.
# ------------------------------------------------------------------------------

if [ -z "${ROOTDIR:-}" ]; then
  echo "Activate CoCoA before managing project links." >&2
  return 1
fi

"${ROOTDIR:?}/.local/bin/python3" -IBS "${ROOTDIR}/installation_scripts/managed_links.py" stop projects || return 1
