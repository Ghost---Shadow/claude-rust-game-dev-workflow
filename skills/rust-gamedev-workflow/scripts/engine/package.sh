#!/usr/bin/env bash
# Purpose: build the release binary (by default a Windows exe, cross-compiled on Linux), check that it needs no DLL that
# Windows does not ship, zip it with a README and version/commit, smoke-test it, print size and SHA-256.
#   bash tools/heavy.sh bash tools/engine/package.sh [--target TRIPLE] [--no-build EXE]     (settings: see package.py)
HERE=$(cd "$(dirname "$0")" && pwd)
for p in python3 python py; do "$p" -c "" >/dev/null 2>&1 && exec "$p" "$HERE/package.py" "$@"; done
echo "PACKAGE FAILED: no python"; exit 1
