#!/usr/bin/env bash
# Purpose: a builder's lane in one command: worktree, branch and a target folder that has the outside crates built already.
#
#   bash tools/process/lane.sh start NAME --in DIR [--at REV] [--from TARGET]
#        DIR/wt/NAME (branch NAME, from REV, default the main branch) and DIR/tgt-NAME, seeded with every built crate that isn't
#        ours from TARGET (default: the fullest DIR/tgt-*). Takes a free core, or refuses when there is none.
#        Every command in the lane starts with `. DIR/wt/NAME.env &&`: the folder, the target and the core.
#   bash tools/process/lane.sh hold NAME --in DIR      its agents are stopped: the core is free for another, nothing is deleted
#   bash tools/process/lane.sh go NAME --in DIR        takes a free core again (also for a worktree that was made by hand)
#   bash tools/process/lane.sh done NAME --in DIR
#        after the merge: takes the worktree, the branch and the target folder away. Refuses while anything is
#        uncommitted or not in the main branch.
#   bash tools/process/lane.sh list --in DIR
#        each lane: its core, commits ahead of and behind the main branch, files changed and not committed, size of its target folder.
#
# One core a lane: as many lanes at work as the machine has
# cores, each held to its own with taskset, so none slows another. A lane queues for heavy.sh only with itself; the wait for free
# memory stays. Without taskset the limit holds, the core doesn't.
# Why seed: a fresh target folder compiles some 150 outside crates again, which is minutes of all cores for every lane. Copying them
# is seconds and about 1 GB. Ours are left out, so nothing of another branch gets in. Not a hard link: cargo may write in place.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd); TOOLS=$(cd "$HERE/.." && pwd)
PY=""; for c in python3 python py; do "$c" -c "" >/dev/null 2>&1 && { PY=$c; break; }; done
[ -n "$PY" ] || { echo "LANE FAILED: no python"; exit 1; }
fail() { echo "LANE FAILED: $*"; exit 1; }
cd "$(git -C "$HERE" rev-parse --show-toplevel)"
MAIN=$("$PY" "$TOOLS/kitconfig.py" get KIT_MAIN_BRANCH main | tr -d '\r')

DO=${1:-}; [ $# -gt 0 ] && shift
NAME=""; DIR=""; AT=$MAIN; FROM=""
while [ $# -gt 0 ]; do
  case "$1" in
    --in) DIR=$2; shift 2 ;;
    --at) AT=$2; shift 2 ;;
    --from) FROM=$2; shift 2 ;;
    -*) fail "unknown argument $1" ;;
    *) NAME=$1; shift ;;
  esac
done
[ -n "$DIR" ] && [ -d "$DIR" ] || { sed -n '4,13p' "$0"; exit 2; }
DIR=$(cd "$DIR" && pwd)

# Not plain nproc: in a shell that a lane's env file holds to its core, that says 1.
CORES=$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc 2>/dev/null || echo 4)
core_of() { sed -n 's/^# core //p' "$DIR/wt/$1.env" 2>/dev/null || true; }

# Writes the lane's env file with the first core that no other lane has.
take_core() {
  local n=$1 c used=" " f
  for f in "$DIR"/wt/*.env; do [ -f "$f" ] && [ "$f" != "$DIR/wt/$n.env" ] && used="$used$(sed -n 's/^# core //p' "$f") "; done
  for ((c = 0; c < CORES; c++)); do case "$used" in *" $c "*) ;; *) break ;; esac; done
  [ "$c" -lt "$CORES" ] || return 1
  cat > "$DIR/wt/$n.env" <<ENV
# core $c
cd "$DIR/wt/$n"
export CARGO_TARGET_DIR="${2:-$DIR/tgt-$n}" CARGO_BUILD_JOBS=1 KIT_TEST_JOBS=1 LP_NUM_THREADS=1 KIT_HEAVY_LOCK="$DIR/wt/$n.lock"
if command -v taskset >/dev/null 2>&1; then taskset -cp $c \$\$ >/dev/null; fi
ENV
  echo "core $c"
}

fullest() { for t in "$DIR"/tgt-*; do [ -d "$t/debug/build" ] && echo "$(ls "$t/debug/build" | wc -l) $t"; done | sort -rn | head -1 | cut -d' ' -f2-; }

case "$DO" in
  start)
    [ -n "$NAME" ] || fail "no name"
    tree="$DIR/wt/$NAME"; target="$DIR/tgt-$NAME"
    [ ! -e "$tree" ] || fail "$tree is there already"
    [ ! -e "$target" ] || fail "$target is there already"
    [ -n "$FROM" ] || FROM=$(fullest)
    mkdir -p "$DIR/wt"
    take_core "$NAME" || fail "all $CORES cores have a lane at work: finish or hold one first"
    git worktree add -q -b "$NAME" "$tree" "$AT" || { rm -f "$tree.env"; fail "no worktree"; }
    if [ -n "$FROM" ] && [ -d "$FROM/debug/build" ]; then
      # Our own packages and what they build, with - and with _.
      leave=$(cargo metadata --format-version 1 --no-deps | "$PY" -c '
import json, sys
names = {n for p in json.load(sys.stdin)["packages"] for n in [p["name"]] + [t["name"] for t in p["targets"]]}
print("\n".join(sorted("--exclude=debug/build/" + v for n in names for v in {n, n.replace("-", "_"), n.replace("_", "-")})))')
      mkdir -p "$target"
      # shellcheck disable=SC2086
      (cd "$FROM" && tar cf - $leave $(ls -d CACHEDIR.TAG .rustc_info.json 2>/dev/null) debug/build) | tar xf - -C "$target"
      echo "seeded from $FROM: $(ls "$target/debug/build" | wc -l) crates"
    else
      echo "nothing to seed from: the first build compiles everything"
    fi
    echo ". $tree.env &&"
    echo "LANE OK $NAME at $(git -C "$tree" rev-parse --short HEAD)" ;;
  hold)
    [ -f "$DIR/wt/$NAME.env" ] || fail "$NAME has no core"
    sed -i.bak 's/^# core .*/# held/' "$DIR/wt/$NAME.env" && rm -f "$DIR/wt/$NAME.env.bak"
    echo "LANE OK $NAME is held" ;;
  go)
    [ -d "$DIR/wt/$NAME" ] || fail "no $DIR/wt/$NAME"
    was=$(sed -n 's/.*CARGO_TARGET_DIR="\([^"]*\)".*/\1/p' "$DIR/wt/$NAME.env" 2>/dev/null || true)
    take_core "$NAME" "${FROM:-$was}" || fail "all $CORES cores have a lane at work: finish or hold one first"
    echo ". $DIR/wt/$NAME.env &&"
    echo "LANE OK $NAME" ;;
  done)
    [ -n "$NAME" ] || fail "no name"
    tree="$DIR/wt/$NAME"
    [ -d "$tree" ] || fail "no $tree"
    [ -z "$(git -C "$tree" status --porcelain)" ] || fail "$tree holds uncommitted work: $(git -C "$tree" status --porcelain | head -3 | tr '\n' ' ')"
    git merge-base --is-ancestor "$NAME" "$MAIN" || fail "$NAME has commits that are not in $MAIN"
    target=$(sed -n 's/.*CARGO_TARGET_DIR="\([^"]*\)".*/\1/p' "$tree.env" 2>/dev/null || true)
    git worktree remove "$tree"
    git branch -q -d "$NAME"
    case "$target" in "$DIR"/tgt-?*) rm -rf "$target" ;; *) rm -rf "${DIR:?}/tgt-$NAME" ;; esac
    rm -f "$tree.env"
    echo "LANE OK $NAME is gone" ;;
  list)
    for tree in "$DIR"/wt/*; do
      [ -e "$tree/.git" ] || continue # a lock folder of heavy.sh is no lane
      n=$(basename "$tree")
      c=$(core_of "$n"); echo "$n: $([ -n "$c" ] && echo "core $c" || echo held), $(git rev-list --count "$MAIN..$n" 2>/dev/null || echo ?) ahead, $(git rev-list --count "$n..$MAIN" 2>/dev/null || echo ?) behind, $(git -C "$tree" status --porcelain | wc -l) uncommitted, $(du -sh "$DIR/tgt-$n" 2>/dev/null | cut -f1 || true)"
    done ;;
  *) sed -n '4,13p' "$0"; exit 2 ;;
esac
