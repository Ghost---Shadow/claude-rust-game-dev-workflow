#!/usr/bin/env bash
# Purpose: the fast gate. Everything that can be known about the code in a minute, before any test runs:
# format (optional), clippy with warnings denied (which holds all of cargo check; plain cargo check with --no-clippy), extra targets (wasm32, windows-gnu, ...),
# simulation lint. Ends with one line: CHECK OK or CHECK FAILED: <reasons>. Exit 0 only for CHECK OK.
#
#   bash tools/engine/check.sh [--fmt] [--no-clippy]
#
# Needs: cargo, Python 3.8+. Settings (environment, else kit.config.json):
#   KIT_CARGO_ROOT          the workspace folder (default: the repo root, else the first folder with a Cargo.toml)
#   KIT_CARGO_TARGET_DIR    a shared target directory, used when CARGO_TARGET_DIR is unset
#   KIT_CHECK_FMT=1         also run `cargo fmt --check`
#   KIT_CHECK_CLIPPY=0      leave clippy out (the last line then says so)
#   KIT_CHECK_TARGETS       extra targets, ';' between them: <triple> or <triple>:<package>,<package>
#   KIT_SIM_CRATES          deterministic simulation crates for sim_lint.py (none: no lint)
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
TOOLS=$(cd "$HERE/.." && pwd)
PY=""
for p in python3 python py; do "$p" -c "" >/dev/null 2>&1 && { PY=$p; break; }; done
[ -n "$PY" ] || { echo "CHECK FAILED: no python"; exit 1; }
cfg() { "$PY" "$TOOLS/kitconfig.py" get "$1" "${2:-}" 2>/dev/null | tr -d '\r'; }

FMT=$(cfg KIT_CHECK_FMT 0); CLIPPY=$(cfg KIT_CHECK_CLIPPY 1)
for a in "$@"; do
  case "$a" in
    --fmt) FMT=1 ;;
    --no-clippy) CLIPPY=0 ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "CHECK FAILED: unknown argument $a"; exit 2 ;;
  esac
done

ROOT=$("$PY" -c 'import sys; sys.path.insert(0, sys.argv[1]); import kitconfig; print(kitconfig.cargo_root() or "")' "$TOOLS" | tr -d '\r')
[ -n "$ROOT" ] && [ -f "$ROOT/Cargo.toml" ] || { echo "CHECK FAILED: no Cargo.toml found (set KIT_CARGO_ROOT)"; exit 1; }
command -v cargo >/dev/null 2>&1 || { echo "CHECK FAILED: cargo is not on PATH"; exit 1; }
if [ -z "${CARGO_TARGET_DIR:-}" ]; then
  shared=$(cfg KIT_CARGO_TARGET_DIR)
  [ -n "$shared" ] && export CARGO_TARGET_DIR="$shared"
fi

FAILED=(); DONE=(); SKIPPED=()
LOG=$(mktemp); trap 'rm -f "$LOG"' EXIT
step() {  # step NAME command...
  local name=$1; shift
  if (cd "$ROOT" && "$@") >"$LOG" 2>&1; then
    echo "ok      $name"; DONE+=("$name")
  else
    echo "FAILED  $name"; FAILED+=("$name")
    # the errors first; the whole tail when the output has no line that starts with "error"
    if grep -qE '(^|: )error' "$LOG"; then grep -E '(^|: )(error|warning)' "$LOG" | head -40; else tail -25 "$LOG"; fi
  fi
}

[ "$FMT" = "1" ] && step "fmt" cargo fmt --all --check
# Clippy is `cargo check` with more to say, and shares nothing with it: both would compile every crate twice.
if [ "$CLIPPY" = "0" ]; then
  step "cargo check" cargo check --workspace --all-targets --message-format=short
  SKIPPED+=("clippy (switched off)")
elif cargo clippy --version >/dev/null 2>&1; then
  step "clippy -D warnings" cargo clippy --workspace --all-targets --message-format=short -- -D warnings
else
  step "cargo check" cargo check --workspace --all-targets --message-format=short
  echo "FAILED  clippy: not installed (rustup component add clippy, or KIT_CHECK_CLIPPY=0)"; FAILED+=("clippy not installed")
fi

IFS=';' read -r -a TARGETS <<<"$(cfg KIT_CHECK_TARGETS)"
for t in "${TARGETS[@]}"; do
  t=${t// /}; [ -n "$t" ] || continue
  triple=${t%%:*}; packages=()
  if [ "$t" != "$triple" ]; then
    IFS=',' read -r -a names <<<"${t#*:}"
    for n in "${names[@]}"; do packages+=(-p "$n"); done
  else
    packages=(--workspace)
  fi
  if command -v rustup >/dev/null 2>&1 && ! rustup target list --installed 2>/dev/null | tr -d '\r' | grep -qx "$triple"; then
    echo "FAILED  target $triple: not installed (rustup target add $triple)"; FAILED+=("target $triple not installed")
    continue
  fi
  step "cargo check --target $triple" cargo check "${packages[@]}" --target "$triple" --message-format=short
done

if [ -n "$(cfg KIT_SIM_CRATES)" ]; then
  step "sim lint" "$PY" "$HERE/sim_lint.py"
else
  SKIPPED+=("sim lint (KIT_SIM_CRATES unset)")
fi

note=""
[ ${#SKIPPED[@]} -gt 0 ] && note=" | not run: $(IFS=';'; echo "${SKIPPED[*]}")"
if [ ${#FAILED[@]} -eq 0 ]; then
  echo "CHECK OK ($(IFS=';'; echo "${DONE[*]}"))$note"; exit 0
fi
echo "CHECK FAILED: $(IFS=';'; echo "${FAILED[*]}")$note"; exit 1
