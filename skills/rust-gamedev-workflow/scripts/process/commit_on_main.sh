#!/usr/bin/env bash
# Purpose: commit and push exact paths on main under the heavy lock, so no other session or script can switch branches mid-commit.
#   tools/process/commit_on_main.sh "message" path [path...]
# A job that checks another branch out in the main checkout does so under the lock (tools/heavy.sh). A commit made between "is
# HEAD main?" and "git commit" could land on that branch; under the lock the check and the commit can't be split.
# Settings: KIT_MAIN_BRANCH (environment or kit.config.json; default main): a cloud session told to work on a given branch
# sets it to that branch. Any Co-Authored-By line is the caller's to put in the message.
set -u
[ $# -ge 2 ] || { echo "usage: commit_on_main.sh \"message\" path [path...]" >&2; exit 2; }
here=$(cd "$(dirname "$0")/../.." && pwd)
cd "$here" || exit 1
if [ -z "${KIT_MAIN_BRANCH:-}" ]; then
  for py in python3 python py; do "$py" -c "" >/dev/null 2>&1 && { KIT_MAIN_BRANCH=$("$py" tools/kitconfig.py get KIT_MAIN_BRANCH main | tr -d '\r'); break; }; done
  export KIT_MAIN_BRANCH
fi
KIT_HEAVY_MIN_FREE_MB=${KIT_HEAVY_MIN_FREE_MB:-0} exec bash "$(dirname "$0")/../heavy.sh" bash -c '
  msg=$1; shift
  main=${KIT_MAIN_BRANCH:-main}
  b=$(git symbolic-ref --short -q HEAD)
  if [ "$b" != "$main" ]; then echo "HEAD is ${b:-detached}, not $main: not committing" >&2; exit 3; fi
  git add -- "$@" || exit 4
  git diff --cached --quiet && { echo "nothing to commit in those paths"; exit 0; }
  git commit -q -m "$msg" || exit 5
  git push -q || git push -q -u origin "$main" || exit 6
  git log --oneline -1
' commit_on_main "$@"
