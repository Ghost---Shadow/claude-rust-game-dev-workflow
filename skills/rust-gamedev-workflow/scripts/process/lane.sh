#!/usr/bin/env bash
# Purpose: a builder's lane in one command: worktree, branch and a target folder that has most of it built already.
#
#   bash tools/process/lane.sh start NAME --in DIR [--at REV] [--from TARGET]
#        DIR/wt/NAME (branch NAME, from REV, default the main branch) and DIR/tgt-NAME, a copy of TARGET
#        (default: DIR/tgt-land, else the fullest DIR/tgt-*). Takes a free place, or refuses when there is none.
#        Every command in the lane starts with `. DIR/wt/NAME.env &&`: the folder, the target and the number of threads.
#        DIR/ag-NAME ($LANE_SCRATCH) is its scratch folder; before/ in it has TARGET's binaries, for "before" pictures.
#   bash tools/process/lane.sh hold NAME --in DIR      its agents are stopped: its place is free for another, nothing is deleted
#   bash tools/process/lane.sh go NAME --in DIR        takes a free place again (also for a worktree that was made by hand)
#   bash tools/process/lane.sh env NAME                prints the lane's env file, from any checkout: `. "$(... env NAME)" &&`
#   bash tools/process/lane.sh done NAME --in DIR
#        after the merge: takes the worktree, the branch and the target folder away. Refuses while anything is
#        uncommitted or not in the main branch.
#   bash tools/process/lane.sh list --in DIR
#        each lane: its place, commits ahead of and behind the main branch, files changed and not committed, size of its target folder.
#
# As many lanes at work as the machine has cores, and each may use all of them: a lane that builds takes what those that read or
# write leave idle; when all build at once, the system shares the cores out. A lane queues for heavy.sh only
# with itself; the wait for free memory stays.
# Why seed: a fresh target folder compiles some 150 outside crates again, which is minutes of all cores for every lane. Our own
# crates and their incremental caches come along: the first build in a new folder compiles ours again (its files are newer), but
# took 152 s with the caches and 227 s without, on a busy machine; after that a line changed is seconds. Best seeded from a lane
# that is at the main branch (`land`, where merges are checked). Not a hard link: cargo may write in place.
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
if [ "$DO" = env ]; then
  tree=$(git worktree list --porcelain | sed -n 's/^worktree //p' | grep "/wt/$NAME\$" | head -1 || true)
  [ -n "$NAME" ] && [ -f "$tree.env" ] || fail "no lane $NAME"
  echo "$tree.env"; exit 0
fi
[ -n "$DIR" ] && [ -d "$DIR" ] || { sed -n '4,15p' "$0"; exit 2; }
DIR=$(cd "$DIR" && pwd)

CORES=$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc 2>/dev/null || echo 4)
place_of() { sed -n 's/^# place //p' "$DIR/wt/$1.env" 2>/dev/null || true; }

# Writes the lane's env file with the first place that no other lane has.
take_place() {
  local n=$1 c used=" " f
  for f in "$DIR"/wt/*.env; do [ -f "$f" ] && [ "$f" != "$DIR/wt/$n.env" ] && used="$used$(sed -n 's/^# place //p' "$f") "; done
  for ((c = 0; c < CORES; c++)); do case "$used" in *" $c "*) ;; *) break ;; esac; done
  [ "$c" -lt "$CORES" ] || return 1
  cat > "$DIR/wt/$n.env" <<ENV
# place $c
cd "$DIR/wt/$n"
export CARGO_TARGET_DIR="${2:-$DIR/tgt-$n}" CARGO_BUILD_JOBS=$CORES KIT_TEST_JOBS=$CORES LP_NUM_THREADS=$CORES KIT_HEAVY_LOCK="$DIR/wt/$n.lock" LANE_SCRATCH="$DIR/ag-$n" LANE_PORT=$((7890 + c))
ENV
  mkdir -p "$DIR/ag-$n"
  echo "place $c"
}

fullest() { [ -d "$DIR/tgt-land/debug/build" ] && { echo "$DIR/tgt-land"; return; }; for t in "$DIR"/tgt-*; do [ -d "$t/debug/build" ] && echo "$(ls "$t/debug/build" | wc -l) $t"; done | sort -rn | head -1 | cut -d' ' -f2-; }

case "$DO" in
  start)
    [ -n "$NAME" ] || fail "no name"
    tree="$DIR/wt/$NAME"; target="$DIR/tgt-$NAME"
    [ ! -e "$tree" ] || fail "$tree is there already"
    [ ! -e "$target" ] || fail "$target is there already"
    [ -n "$FROM" ] || FROM=$(fullest)
    mkdir -p "$DIR/wt"
    take_place "$NAME" || fail "there are $CORES lanes at work: finish or hold one first"
    git worktree add -q -b "$NAME" "$tree" "$AT" || { rm -f "$tree.env"; fail "no worktree"; }
    if [ -n "$FROM" ] && [ -d "$FROM/debug/build" ]; then
      mkdir -p "$target"
      cp -a "$FROM/." "$target/"
      mkdir -p "$DIR/ag-$NAME/before" # the game as it was, for "before" pictures: no build of an old commit
      find "$target/debug" -maxdepth 1 -type f -perm -u+x -exec cp -p {} "$DIR/ag-$NAME/before/" \;
      echo "seeded from $FROM: $(ls "$target/debug/build" | wc -l) crates"
    else
      echo "nothing to seed from: the first build compiles everything"
    fi
    echo ". $tree.env &&"
    echo "LANE OK $NAME at $(git -C "$tree" rev-parse --short HEAD)" ;;
  hold)
    [ -f "$DIR/wt/$NAME.env" ] || fail "$NAME has no place"
    sed -i.bak 's/^# place .*/# held/' "$DIR/wt/$NAME.env" && rm -f "$DIR/wt/$NAME.env.bak"
    echo "LANE OK $NAME is held" ;;
  go)
    [ -d "$DIR/wt/$NAME" ] || fail "no $DIR/wt/$NAME"
    was=$(sed -n 's/.*CARGO_TARGET_DIR="\([^"]*\)".*/\1/p' "$DIR/wt/$NAME.env" 2>/dev/null || true)
    take_place "$NAME" "${FROM:-$was}" || fail "there are $CORES lanes at work: finish or hold one first"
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
      c=$(place_of "$n"); echo "$n: $([ -n "$c" ] && echo "place $c" || echo held), $(git rev-list --count "$MAIN..$n" 2>/dev/null || echo ?) ahead, $(git rev-list --count "$n..$MAIN" 2>/dev/null || echo ?) behind, $(git -C "$tree" status --porcelain | wc -l) uncommitted, $(du -sh "$DIR/tgt-$n" 2>/dev/null | cut -f1 || true)"
    done ;;
  *) sed -n '4,15p' "$0"; exit 2 ;;
esac
