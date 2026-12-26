#!/usr/bin/env python3
"""Run the project's bench command, compare with the stored baseline, report regressions past a percentage.

    python tools/engine/perf.py                 run KIT_BENCH_CMD and compare
    python tools/engine/perf.py --update        run it and make the result the baseline (commit the file)
    python tools/engine/perf.py --repeat 3      the best of three runs for each metric (timings are noisy)

THE CONTRACT. KIT_BENCH_CMD (for example "cargo run --release -p game -- bench") runs from the cargo root, exits 0 and
prints a line per metric: `BENCH <name> <number> [unit]`. Lower is better, except for names ending in `_fps`, `_per_s`
or `_throughput`. A line `ADAPTER <name>` records the GPU. The baseline (KIT_PERF_BASELINE, default
docs/perf-baseline.json) remembers the machine; a run on another machine or adapter is NOT COMPARABLE, never a pass.
KIT_PERF_TOLERANCE_PCT (default 10) is how much worse a metric may get. Exit 0 within, 1 regressed or the bench failed,
3 nothing to compare. Run it with nothing else heavy on the machine (tools/heavy.sh). Needs: Python 3.8+.
"""
import argparse
import json
import os
import platform
import subprocess
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402

HIGHER = ("_fps", "_per_s", "_throughput")


def machine():
    return "%s %s, %s, %d cores" % (platform.system(), platform.machine(), platform.processor() or "?", os.cpu_count() or 0)


def bench(cmd, cwd, env, timeout):
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except (subprocess.TimeoutExpired, OSError) as e:
        sys.exit("PERF FAILED: %s" % e)
    if r.returncode != 0:
        sys.exit("PERF FAILED: the bench exited %d:\n%s" % (r.returncode, (r.stderr or r.stdout)[-2000:]))
    metrics, adapter = {}, ""
    for line in r.stdout.splitlines():
        parts = line.split()
        if line.startswith("ADAPTER "):
            adapter = line[8:].strip()
        elif len(parts) >= 3 and parts[0] == "BENCH":
            try:
                metrics[parts[1]] = float(parts[2])
            except ValueError:
                pass
    if not metrics:
        sys.exit("PERF FAILED: the bench printed no `BENCH <name> <number>` line")
    return metrics, adapter


def better(name, a, b):
    return max(a, b) if name.endswith(HIGHER) else min(a, b)


def worse_by(name, base, now):
    """How much worse `now` is than `base`, in percent (negative: better)."""
    if base == 0:
        return 0.0 if now == 0 else 100.0
    change = (now - base) / abs(base) * 100
    return -change if name.endswith(HIGHER) else change


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=kitconfig.get_int("KIT_BENCH_TIMEOUT_S", 900))
    a = ap.parse_args(argv)
    repo = kitconfig.repo_root()
    cmd = kitconfig.get_cmd("KIT_BENCH_CMD")
    if not cmd:
        print('PERF NOT CHECKED: KIT_BENCH_CMD is unset, for example "cargo run --release -p game -- bench"')
        return 3
    metrics, adapter = {}, ""
    for _ in range(max(1, a.repeat)):
        got, adapter = bench(cmd, kitconfig.cargo_root(repo) or repo, kitconfig.target_dir(), a.timeout)
        for k, v in got.items():
            metrics[k] = better(k, metrics[k], v) if k in metrics else v
    path = os.path.join(repo, *kitconfig.get("KIT_PERF_BASELINE", "docs/perf-baseline.json").split("/"))
    now = {"machine": machine(), "adapter": adapter, "metrics": metrics}
    if a.update:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(now, f, indent=1, sort_keys=True)
            f.write("\n")
        print("PERF BASELINE written: %s (%d metrics)" % (os.path.relpath(path, repo), len(metrics)))
        return 0
    if not os.path.isfile(path):
        for k, v in sorted(metrics.items()):
            print("  %-28s %g" % (k, v))
        print("PERF NOT CHECKED: no baseline yet (--update makes one)")
        return 3
    with open(path, encoding="utf-8") as f:
        base = json.load(f)
    if (base.get("machine"), base.get("adapter")) != (now["machine"], adapter):
        print("PERF NOT COMPARABLE: baseline from [%s | %s], this is [%s | %s]"
              % (base.get("machine"), base.get("adapter"), now["machine"], adapter))
        return 3
    limit = kitconfig.get_float("KIT_PERF_TOLERANCE_PCT", 10)
    regressed, missing = [], sorted(set(base["metrics"]) - set(metrics))
    for k, v in sorted(metrics.items()):
        if k not in base["metrics"]:
            print("  %-28s %g  (new, no baseline)" % (k, v))
            continue
        w = worse_by(k, base["metrics"][k], v)
        mark = "REGRESSED" if w > limit else "ok"
        regressed += [k] if w > limit else []
        print("  %-28s %g -> %g  %+.1f%% worse  %s" % (k, base["metrics"][k], v, w, mark))
    for k in missing:
        print("  %-28s gone from the bench" % k)
    if regressed or missing:
        print("PERF FAILED: %s" % ", ".join(["regressed " + k for k in regressed] + ["missing " + k for k in missing]))
        return 1
    print("PERF OK: %d metrics within %g%%" % (len(metrics), limit))
    return 0


if __name__ == "__main__":
    sys.exit(main())
