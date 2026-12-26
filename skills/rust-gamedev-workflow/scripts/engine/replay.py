#!/usr/bin/env python3
"""Determinism gate: run a recorded input replay headless twice and compare the state hashes.

    python tools/engine/replay.py tests/replays/first_hour.replay [more ...]
    python tools/engine/replay.py                      every file under KIT_REPLAY_DIR (default tests/replays, *.replay)
    python tools/engine/replay.py --bless <file>       write <file>.hash from this run: the expected hashes, committed

THE CONTRACT. KIT_REPLAY_CMD (for example "cargo run --release -p game -- replay") is run from the cargo root with
`--replay FILE` appended. It plays the recorded inputs headless to the end, exits 0, and prints one or more lines
`STATE_HASH <hex>` or `STATE_HASH <tick> <hex>` (a hash of the whole simulation state, at checkpoints). Both runs must
print the same lines; when <file>.hash exists they must also equal it, so a change of behaviour is seen and blessed on
purpose. KIT_REPLAY_CMD_B, when set, is used for the second run (another build: release against debug, another target),
which is the stronger test. Exit 0 only when every replay is equal. Needs: Python 3.8+.
"""
import argparse
import glob
import os
import subprocess
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402


class ReplayError(Exception):
    pass


def hashes(cmd, path, cwd, env, timeout):
    try:
        r = subprocess.run(cmd + ["--replay", path], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ReplayError("ran past %d s" % timeout)
    except OSError as e:
        raise ReplayError("cannot run %r: %s" % (cmd[0], e))
    if r.returncode != 0:
        raise ReplayError("exited %d: %s" % (r.returncode, (r.stderr or r.stdout)[-1500:]))
    found = [" ".join(l.split()[1:]) for l in r.stdout.splitlines() if l.startswith("STATE_HASH ")]
    if not found:
        raise ReplayError("printed no STATE_HASH line")
    return found


def first_difference(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return "checkpoint %d: %s against %s" % (i, x, y)
    return "%d checkpoints against %d" % (len(a), len(b))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--bless", action="store_true")
    ap.add_argument("--timeout", type=int, default=kitconfig.get_int("KIT_REPLAY_TIMEOUT_S", 600))
    a = ap.parse_args(argv)
    repo = kitconfig.repo_root()
    cargo = kitconfig.cargo_root(repo) or repo
    env = kitconfig.target_dir()
    cmd = kitconfig.get_cmd("KIT_REPLAY_CMD")
    if not cmd:
        print('REPLAY NOT CHECKED: KIT_REPLAY_CMD is unset, for example "cargo run --release -p game -- replay"')
        return 3
    second = kitconfig.get_cmd("KIT_REPLAY_CMD_B") or cmd
    files = a.files or sorted(glob.glob(os.path.join(repo, *kitconfig.get("KIT_REPLAY_DIR", "tests/replays").split("/"),
                                                     "**", "*.replay"), recursive=True))
    if not files:
        print("REPLAY NOT CHECKED: no replay files")
        return 3
    bad = 0
    for f in files:
        path = os.path.abspath(f)
        name = os.path.relpath(path, repo)
        try:
            one = hashes(cmd, path, cargo, env, a.timeout)
            two = hashes(second, path, cargo, env, a.timeout)
            if one != two:
                raise ReplayError("NOT DETERMINISTIC, two runs differ at " + first_difference(one, two))
            golden = path + ".hash"
            if a.bless:
                with open(golden, "w", encoding="utf-8", newline="\n") as out:
                    out.write("\n".join(one) + "\n")
                print("blessed  %s (%d checkpoints)" % (name, len(one)))
            elif os.path.isfile(golden):
                with open(golden, encoding="utf-8") as g:
                    want = g.read().split("\n")
                want = [l for l in want if l]
                if one != want:
                    raise ReplayError("CHANGED from %s.hash at %s (bless it only if the change was meant)"
                                      % (name, first_difference(want, one)))
                print("equal    %s (%d checkpoints, twice, and as blessed)" % (name, len(one)))
            else:
                print("equal    %s (%d checkpoints, twice; no .hash to compare with)" % (name, len(one)))
        except ReplayError as e:
            bad += 1
            print("FAILED   %s: %s" % (name, e))
    print("REPLAY %s: %d of %d replays" % ("FAILED" if bad else "OK", bad or len(files), len(files)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
