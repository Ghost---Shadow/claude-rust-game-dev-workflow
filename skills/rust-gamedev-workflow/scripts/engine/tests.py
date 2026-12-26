#!/usr/bin/env python3
"""Named tests or packages, each test with a wall-clock limit and its own time.

    python tools/engine/tests.py                     the packages the git diff touches, and the packages that depend on them
    python tools/engine/tests.py economy save::      tests whose name holds one of these words, in every package
    python tools/engine/tests.py -p game -p sim      these packages
    python tools/engine/tests.py --all               everything (a heavy job: run it under tools/heavy.sh)
    python tools/engine/tests.py --list              which packages the diff picks, and why; runs nothing

  --timeout S        limit for ONE test (default KIT_TEST_TIMEOUT_S or 60)
  --jobs N           tests run at once (default KIT_TEST_JOBS or 1)
  --include-ignored  also run #[ignore] tests
  --doc              also run doctests (cargo test --doc), as one block
  --release          build in release
  --base REV         what the diff is taken against (default: the merge base with KIT_MAIN_BRANCH)
  --json             print the whole summary as JSON

Each test runs in its own process (`<test binary> <name> --exact`), so its time and its limit are its own and one that
hangs or crashes doesn't take the others with it. A test that was ignored, or that printed a line starting `SKIP:` or
`NOT CHECKED`, is reported NOT CHECKED, never as passed. Running nothing is not OK. The last line is
`TESTS OK ...` or `TESTS FAILED ...`; the results are also written to KIT_TEST_OUT (default <temp>/kit-tests) for
tools/engine/test_times_html.py. Needs: Python 3.8+, cargo, git.
"""
import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import tempfile
import time

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402

SKIP_LINE = re.compile(r"^\s*(SKIP(PED)?:|NOT CHECKED)", re.M)
# A change to one of these (relative to the cargo root) touches every package.
EVERYTHING = ("Cargo.toml", "Cargo.lock", "rust-toolchain", "rust-toolchain.toml", ".cargo/")


def run(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def metadata(root):
    r = run(["cargo", "metadata", "--format-version", "1", "--no-deps"], root)
    if r.returncode != 0:
        sys.exit("TESTS FAILED: cargo metadata: " + r.stderr.strip()[-800:])
    data = json.loads(r.stdout)
    packages = {}
    for p in data["packages"]:
        packages[p["name"]] = {"dir": os.path.realpath(os.path.dirname(p["manifest_path"])), "id": p["id"],
                               "deps": {d["name"] for d in p["dependencies"]}}
    return packages


def changed_files(root, base):
    """Files changed against `base` (committed, staged, unstaged and untracked), relative to the git top level."""
    top = run(["git", "rev-parse", "--show-toplevel"], root)
    if top.returncode != 0:
        return None, None, "not a git repository"
    top = top.stdout.strip()
    if not base:
        main = kitconfig.get("KIT_MAIN_BRANCH", "main")
        for ref in (main, "origin/" + main):
            m = run(["git", "merge-base", "HEAD", ref], top)
            if m.returncode == 0:
                base = m.stdout.strip()
                break
        base = base or "HEAD"
    diff = run(["git", "diff", "--name-only", "-z", base], top)
    if diff.returncode != 0:
        return None, None, "git diff against %s failed: %s" % (base, diff.stderr.strip()[-200:])
    new = run(["git", "ls-files", "--others", "--exclude-standard", "-z"], top)
    files = sorted({f for f in (diff.stdout + new.stdout).split("\0") if f})
    return top, files, base


def affected(packages, root, top, files):
    """(package -> why) for the changed files, with every package that depends on a touched one; and the files no
    package owns."""
    root = os.path.realpath(root)
    why, outside = {}, []
    by_depth = sorted(packages.items(), key=lambda kv: -len(kv[1]["dir"]))
    for f in files:
        path = os.path.realpath(os.path.join(top, f))
        rel = os.path.relpath(path, root).replace("\\", "/")
        if any(rel == e or (e.endswith("/") and rel.startswith(e)) for e in EVERYTHING):
            return {n: "%s changed" % rel for n in packages}, outside
        for name, p in by_depth:
            if path == p["dir"] or path.startswith(p["dir"] + os.sep):
                why.setdefault(name, "changed: " + rel)
                break
        else:
            outside.append(rel)
    grew = True
    while grew:
        grew = False
        for name, p in packages.items():
            if name not in why:
                hit = sorted(p["deps"] & set(why))
                if hit:
                    why[name] = "depends on " + hit[0]
                    grew = True
    return why, outside


def build(root, packages, release, env):
    """[(package, target name, executable, package dir)] for the test binaries."""
    cmd = ["cargo", "test", "--no-run", "--message-format=json-render-diagnostics"]
    for name in packages:
        cmd += ["-p", name]
    if release:
        cmd.append("--release")
    r = subprocess.run(cmd, cwd=root, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("TESTS FAILED: the tests did not build (errors above)")
        sys.exit(1)
    by_id = {p["id"]: n for n, p in metadata(root).items()}
    dirs = {n: p["dir"] for n, p in metadata(root).items()}
    found = []
    for line in r.stdout.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("reason") == "compiler-artifact" and m.get("executable") and m.get("profile", {}).get("test"):
            name = by_id.get(m["package_id"])
            if name in packages:
                found.append((name, m["target"]["name"], m["executable"], dirs[name]))
    return sorted(set(found))


def list_tests(exe, cwd, env, ignored=False):
    """The test names of a libtest binary, or None when it has no libtest harness."""
    cmd = [exe, "--list", "--format", "terse"] + (["--ignored"] if ignored else [])
    try:
        r = run(cmd, cwd, env=env, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    return [line[: -len(": test")] for line in r.stdout.splitlines() if line.endswith(": test")]


def one(job, timeout, env):
    package, target, exe, cwd, name, ignored = job
    cmd = [exe] if name is None else [exe, name, "--exact", "--nocapture", "--test-threads=1"]
    if ignored:
        cmd.append("--include-ignored")
    env = dict(env, CARGO_MANIFEST_DIR=cwd)
    start = time.monotonic()
    try:
        r = run(cmd, cwd, env=env, timeout=timeout)
        out = r.stdout + r.stderr
        if r.returncode != 0:
            status = "FAILED"
        elif SKIP_LINE.search(out):
            status = "NOT CHECKED"
        else:
            status = "ok"
    except subprocess.TimeoutExpired as e:
        out = "".join(x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "") for x in (e.stdout, e.stderr))
        status = "TIMEOUT"
    except OSError as e:
        out, status = str(e), "FAILED"
    return {"package": package, "target": target, "test": name or "(whole binary)", "status": status,
            "seconds": round(time.monotonic() - start, 3), "output": "" if status == "ok" else out[-3000:]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("-p", "--package", action="append", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--base")
    ap.add_argument("--timeout", type=float, default=kitconfig.get_float("KIT_TEST_TIMEOUT_S", 60))
    ap.add_argument("--jobs", type=int, default=kitconfig.get_int("KIT_TEST_JOBS", 1))
    ap.add_argument("--include-ignored", action="store_true")
    ap.add_argument("--doc", action="store_true")
    ap.add_argument("--release", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    root = kitconfig.cargo_root()
    if not root:
        sys.exit("TESTS FAILED: no Cargo.toml found (set KIT_CARGO_ROOT)")
    env = kitconfig.target_dir()
    packages = metadata(root)

    notes = []
    if a.package:
        unknown = [p for p in a.package if p not in packages]
        if unknown:
            sys.exit("TESTS FAILED: no such package: %s (have: %s)" % (", ".join(unknown), ", ".join(sorted(packages))))
        chosen = {p: "named" for p in a.package}
    elif a.all or a.names:
        chosen = {p: "all" for p in packages}
    else:
        top, files, base = changed_files(root, a.base)
        if files is None:
            sys.exit("TESTS FAILED: cannot tell what changed (%s); name packages or use --all" % base)
        chosen, outside = affected(packages, root, top, files)
        if outside:
            notes.append("changed files no package owns (no test was chosen for them): " + ", ".join(outside[:8])
                         + (" ..." if len(outside) > 8 else ""))
    if a.list:
        for name in sorted(chosen):
            print("%-24s %s" % (name, chosen[name]))
        for n in notes:
            print("note: " + n)
        print("%d of %d packages" % (len(chosen), len(packages)))
        return 0
    if not chosen:
        for n in notes:
            print("note: " + n)
        print("TESTS NOTHING RAN: the diff touches no package. Name packages or use --all.")
        return 3

    started = time.time()
    jobs, skipped = [], []
    for package, target, exe, cwd in build(root, set(chosen), a.release, env):
        names = list_tests(exe, cwd, env)
        if names is None:  # harness = false: the binary is the test
            if not a.names:
                jobs.append((package, target, exe, cwd, None, False))
            continue
        ignored = set(list_tests(exe, cwd, env, ignored=True) or [])
        for name in names:
            if a.names and not any(w in name for w in a.names):
                continue
            if name in ignored and not a.include_ignored:
                skipped.append({"package": package, "target": target, "test": name, "status": "NOT CHECKED",
                                "seconds": 0.0, "output": "#[ignore]"})
            else:
                jobs.append((package, target, exe, cwd, name, name in ignored))
    with concurrent.futures.ThreadPoolExecutor(max(1, a.jobs)) as pool:
        results = list(pool.map(lambda j: one(j, a.timeout, env), jobs))
    if a.doc:
        cmd = ["cargo", "test", "--doc"] + [x for p in sorted(chosen) for x in ("-p", p)]
        t0 = time.monotonic()
        try:
            r = run(cmd, root, env=env, timeout=max(a.timeout * 10, 600))
            status, out = ("ok", "") if r.returncode == 0 else ("FAILED", (r.stdout + r.stderr)[-3000:])
            if r.returncode != 0 and "no library targets" in r.stderr:
                status, out = "NOT CHECKED", "no library targets"
        except subprocess.TimeoutExpired:
            status, out = "TIMEOUT", ""
        results.append({"package": "*", "target": "doc", "test": "doctests", "status": status,
                        "seconds": round(time.monotonic() - t0, 3), "output": out})
    else:
        notes.append("doctests not run (--doc)")
    results += skipped

    count = {s: sum(1 for r in results if r["status"] == s) for s in ("ok", "FAILED", "TIMEOUT", "NOT CHECKED")}
    ran = count["ok"] + count["FAILED"] + count["TIMEOUT"]
    bad = count["FAILED"] + count["TIMEOUT"]
    summary = {"when": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started)), "packages": sorted(chosen),
               "seconds": round(time.time() - started, 1), "passed": count["ok"], "failed": count["FAILED"],
               "timeout": count["TIMEOUT"], "not_checked": count["NOT CHECKED"], "notes": notes, "results": results}
    out_dir = kitconfig.get("KIT_TEST_OUT", os.path.join(tempfile.gettempdir(), "kit-tests"))
    try:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "%s-%d.json" % (time.strftime("%Y%m%d-%H%M%S"), os.getpid())), "w",
                  encoding="utf-8") as f:
            json.dump(summary, f)
    except OSError as e:
        notes.append("results not saved: %s" % e)

    verdict = "FAILED" if bad else ("OK" if ran else "NOTHING RAN")
    if a.json:
        print(json.dumps(dict(summary, verdict=verdict), indent=1))
    else:
        for r in results:
            if r["status"] in ("FAILED", "TIMEOUT"):
                print("\n%s %s::%s (%s s)\n%s" % (r["status"], r["package"], r["test"], r["seconds"], r["output"].rstrip()))
        for r in results:
            if r["status"] == "NOT CHECKED":
                print("NOT CHECKED %s::%s" % (r["package"], r["test"]))
        slow = sorted((r for r in results if r["seconds"] >= 1), key=lambda r: -r["seconds"])[:5]
        if slow:
            print("slowest: " + ", ".join("%s %.1f s" % (r["test"], r["seconds"]) for r in slow))
        for n in notes:
            print("note: " + n)
        print("TESTS %s: %d passed, %d failed, %d timed out, %d not checked, %s s, packages: %s"
              % (verdict, count["ok"], count["FAILED"], count["TIMEOUT"], count["NOT CHECKED"], summary["seconds"],
                 ",".join(sorted(chosen))))
    return 1 if bad else (0 if ran else 3)


if __name__ == "__main__":
    sys.exit(main())
