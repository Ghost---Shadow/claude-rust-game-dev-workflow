#!/usr/bin/env python3
"""The picture-review tier: take every fixed view (views.json beside this file) and pair it with the last run's picture.

A tier of checks where the game is photographed in specific places once in a while and a cheap reviewer agent goes
through the pictures to make sure nothing looks wrong or out of place. See docs/process/picture-review.md.

    python tools/engine/review/run.py                    every group
    python tools/engine/review/run.py example_aerials    only that group

Writes runs/<stamp>/<name>.png (with shot.py's sidecar) and runs/<stamp>.collected.json: for each view the picture, the
previous run's picture of the same view, and the group's `look_for`. The picture-reviewer agent reads that file and
writes the report. The runs folder is not committed. Needs: Python 3.8+, KIT_SHOT_CMD (see tools/engine/shot.py).
"""
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SHOT = os.path.join(os.path.dirname(HERE), "shot.py")
RUNS = os.path.join(HERE, "runs")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def previous_pictures():
    found = {}
    for path in sorted(glob.glob(os.path.join(RUNS, "*.collected.json")), reverse=True):
        for v in load(path)["views"]:
            if v.get("ok") and v["name"] not in found and os.path.isfile(v["picture"]):
                found[v["name"]] = v["picture"]
    return found


def main(groups):
    spec = load(os.path.join(HERE, "views.json"))["groups"]
    unknown = [g for g in groups if g not in spec]
    if unknown:
        sys.exit("REVIEW FAILED: no such group: " + ", ".join(unknown))
    before = previous_pictures()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    folder = os.path.join(RUNS, stamp)
    os.makedirs(folder, exist_ok=True)
    run = {"stamp": stamp, "views": []}
    for g, group in spec.items():
        if groups and g not in groups:
            continue
        for v in group["views"]:
            png = os.path.join(folder, v["name"] + ".png")
            cmd = [sys.executable, SHOT, "--out", png]
            cmd += ["--camera", v["camera"]] if v.get("camera") else ["--view", v.get("view", v["name"])]
            for key in ("state", "time"):
                if v.get(key):
                    cmd += ["--" + key, str(v[key])]
            if v.get("hud"):
                cmd.append("--hud")
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            ok = r.returncode == 0 and os.path.isfile(png)
            run["views"].append({"group": g, "name": v["name"], "ok": ok, "picture": png if ok else None,
                                 "problem": "" if ok else (r.stdout + r.stderr).strip()[-600:],
                                 "previous_picture": before.get(v["name"]), "look_for": group["look_for"]})
            print("%s %s" % ("ok    " if ok else "FAILED", v["name"]))
    out = os.path.join(RUNS, stamp + ".collected.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(run, f, indent=1)
    bad = sum(not v["ok"] for v in run["views"])
    print("%d of %d pictures taken: %s" % (len(run["views"]) - bad, len(run["views"]), out))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
