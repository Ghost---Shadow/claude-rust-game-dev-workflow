#!/usr/bin/env bash
# Purpose: a builder's lane in one command: worktree, branch and a target folder that has the outside crates built already.
#
#   bash tools/process/lane.sh start NAME --in DIR [--at REV] [--from TARGET]
#        DIR/wt/NAME (branch NAME, from REV, default the main branch) and DIR/tgt-NAME, seeded with every built crate that isn't
#        ours from TARGET (default: the fullest DIR/tgt-*). Prints the line that each command in the lane starts with.
#   bash tools/process/lane.sh done NAME --in DIR
#        after the merge: takes the worktree, the branch and the target folder away. Refuses while anything is
#        uncommitted or not in the main branch.
#   bash tools/process/lane.sh list --in DIR
#        each lane: commits ahead of and behind the main branch, files changed and not committed, size of its target folder.
#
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

fullest() { for t in "$DIR"/tgt-*; do [ -d "$t/debug/build" ] && echo "$(ls "$t/debug/build" | wc -l) $t"; done | sort -rn | head -1 | cut -d' ' -f2-; }

case "$DO" in
  start)
    [ -n "$NAME" ] || fail "no name"
    tree="$DIR/wt/$NAME"; target="$DIR/tgt-$NAME"
    [ ! -e "$tree" ] || fail "$tree is there already"
    [ ! -e "$target" ] || fail "$target is there already"
    [ -n "$FROM" ] || FROM=$(fullest)
    mkdir -p "$DIR/wt"
    git worktree add -q -b "$NAME" "$tree" "$AT"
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
    echo "cd $tree && export CARGO_TARGET_DIR=$target CARGO_BUILD_JOBS=2 &&"
    echo "LANE OK $NAME at $(git -C "$tree" rev-parse --short HEAD)" ;;
  done)
    [ -n "$NAME" ] || fail "no name"
    tree="$DIR/wt/$NAME"
    [ -d "$tree" ] || fail "no $tree"
    [ -z "$(git -C "$tree" status --porcelain)" ] || fail "$tree holds uncommitted work: $(git -C "$tree" status --porcelain | head -3 | tr '\n' ' ')"
    git merge-base --is-ancestor "$NAME" "$MAIN" || fail "$NAME has commits that are not in $MAIN"
    git worktree remove "$tree"
    git branch -q -d "$NAME"
    rm -rf "${DIR:?}/tgt-$NAME"
    echo "LANE OK $NAME is gone" ;;
  list)
    for tree in "$DIR"/wt/*; do
      [ -d "$tree" ] || continue
      n=$(basename "$tree")
      echo "$n: $(git rev-list --count "$MAIN..$n" 2>/dev/null || echo ?) ahead, $(git rev-list --count "$n..$MAIN" 2>/dev/null || echo ?) behind, $(git -C "$tree" status --porcelain | wc -l) uncommitted, $(du -sh "$DIR/tgt-$n" 2>/dev/null | cut -f1 || true)"
    done ;;
  *) sed -n '4,13p' "$0"; exit 2 ;;
esac
