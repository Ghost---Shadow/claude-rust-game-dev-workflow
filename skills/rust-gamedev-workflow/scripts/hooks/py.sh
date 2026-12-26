#!/usr/bin/env bash
# Purpose: run a hook's Python script with whichever of python3, python or py really works, and never fail.
#   bash tools/hooks/py.sh <script.py in this folder> [args]      stdin goes to the script
# A hook must never get in the way of the work: no Python, a missing script or a crash all end in exit 0.
here=$(cd "$(dirname "$0")" 2>/dev/null && pwd) || exit 0
for p in python3 python py; do
  "$p" -c "" </dev/null >/dev/null 2>&1 || continue
  "$p" "$here/$1" "${@:2}"
  break
done
exit 0
