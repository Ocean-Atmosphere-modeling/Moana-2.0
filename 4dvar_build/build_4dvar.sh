#!/bin/bash
# Build the 4D-Var ROMS executable from ../moana4dvar.h
#
# Usage (from any directory):
#   /projects/f_omg_1/moa/moana/Nikki_run/4dvar_build/build_4dvar.sh
#
# Result: romsM and Build_romsM/ in this folder (4dvar_build),
#         compile log in build.log.
# The forward-run romsM one level up (Nikki_run) is not touched.

# Moana-2.0 repository (holds scripts/build_roms.sh and the roms submodule)
REPO=/scratch/ss4338/Project/Moana-2.0

# Folder that holds moana4dvar.h
HEADER_DIR=/projects/f_omg_1/moa/moana/Nikki_run

# Number of parallel compile jobs
JOBS=8

# build_roms.sh puts the executable in the current directory,
# so move into this script's folder first.
cd "$(dirname "$0")" || exit 1

# ROMS_APPLICATION sets the header name: MOANA4DVAR -> moana4dvar.h
export ROMS_APPLICATION=MOANA4DVAR

"${REPO}/scripts/build_roms.sh" "${HEADER_DIR}" -j ${JOBS} > build.log 2>&1
STATUS=$?

tail -n 3 build.log
exit ${STATUS}
