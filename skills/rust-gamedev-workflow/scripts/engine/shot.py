#!/usr/bin/env python3
"""Pictures through the project's own headless shot command.

    python tools/engine/shot.py --view shop_door                    a named view (views.json, or a name the game knows)
    python tools/engine/shot.py --camera 2,1.7,-3,45,10[,60]        x,y,z,yaw,pitch[,fov]; write --camera=-2,... for a
                                                                    west-of-origin x (or just give it: it is handled)
    python tools/engine/shot.py shop_door bench lineup-materials    several views at once
    python tools/engine/shot.py --view bench --at HEAD~3            the same view as an older commit drew it
    python tools/engine/shot.py --view bench --pair main --box 4-2 [--title "..."]
                                  before (commit `main`) and after (the working tree) for docs/human-review/<date>/
    python tools/engine/shot.py --list                              the named views

  --size WxH (KIT_SHOT_SIZE, 1280x720)   --settle N frames (KIT_SHOT_SETTLE, 8)   --state SAVE   --hud   --time T
  --out FILE.png | DIR (default docs/shots/)

THE CONTRACT the game's binary has to meet. KIT_SHOT_CMD (for example "cargo run --release -p game -- shot") is run from
the cargo root with these arguments appended, and must render headless, write the PNG and exit 0:

    --camera x,y,z,yaw,pitch[,fov] | --view NAME   --size WxH   --settle N   --out FILE.png   [--state SAVE] [--hud] [--time T]

yaw 0 looks along +z, pitch positive looks down, angles in degrees. --settle N renders N frames before the picture so that
temporal effects converge. The same arguments on the same commit must give the same picture (fixed seed, fixed clock).
A line `ADAPTER <name>` on stdout is recorded: a picture from a software rasteriser says nothing about speed.

Beside each picture a FILE.json records the commit, whether the tree was dirty, the camera, state, size and command.
--at builds the commit in a temporary git worktree with its own target directory (KIT_SHOT_TARGET_DIR, else
<target>/kit-at), so it can never leave a stale binary for the working tree. A blank or near-uniform picture is refused.
Needs: Python 3.8+, git, Pillow (for the blank check and the pairs), the game's shot command.
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


class ShotError(Exception):
    pass


def git(args, cwd):
    r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip() if r.returncode == 0 else None


def views_path(repo):
    given = kitconfig.get("KIT_SHOT_VIEWS")
    return os.path.join(repo, given) if given else os.path.join(HERE, "views.json")


def load_views(repo):
    path = views_path(repo)
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("views", {})


def blank_reason(path, size):
    """Why the picture is no picture, '' when it looks like one, None when it cannot be checked (no Pillow)."""
    try:
        from PIL import Image, ImageStat
    except ImportError:
        return None
    try:
        with Image.open(path) as im:
            got = im.size
            small = im.convert("RGB").resize((96, 54), Image.NEAREST)
    except Exception as e:  # a truncated or foreign file
        return "it is not a readable image (%s)" % e
    if size and got != size:
        return "it is %dx%d, not the %dx%d asked for" % (got + size)
    stat = ImageStat.Stat(small)
    lo, hi = zip(*small.getextrema())
    if max(stat.stddev) < 2.0 or max(h - l for l, h in zip(lo, hi)) < 8:
        return "it is blank or nearly one colour (mean %s): camera inside a wall, nothing loaded, or nothing lit" % (
            "/".join("%d" % m for m in stat.mean))
    return ""


def shoot(tree_cargo, env, cmd, spec, out, args):
    """Runs the shot command once; returns (adapter, seconds, note)."""
    w, h = args.size
    full = list(cmd)
    if spec.get("camera"):
        full += ["--camera", spec["camera"]]
    else:
        full += ["--view", spec["view"]]
    full += ["--size", "%dx%d" % (w, h), "--settle", str(args.settle), "--out", out]
    state = args.state or spec.get("state")
    if state:
        full += ["--state", state]
    if args.hud or spec.get("hud"):
        full.append("--hud")
    when = args.time or spec.get("time")
    if when:
        full += ["--time", str(when)]
    if os.path.exists(out):
        os.remove(out)
    start = time.monotonic()
    try:
        r = subprocess.run(full, cwd=tree_cargo, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=args.timeout)
    except subprocess.TimeoutExpired:
        raise ShotError("the shot command ran past %d s (--timeout)" % args.timeout)
    except OSError as e:
        raise ShotError("cannot run the shot command %r: %s" % (full[0], e))
    seconds = round(time.monotonic() - start, 1)
    if r.returncode != 0:
        raise ShotError("the shot command exited %d:\n%s" % (r.returncode, (r.stderr or r.stdout)[-2500:]))
    if not os.path.isfile(out):
        raise ShotError("the shot command exited 0 but wrote no %s" % out)
    adapter = next((l[8:].strip() for l in r.stdout.splitlines() if l.startswith("ADAPTER ")), None)
    reason = blank_reason(out, (w, h))
    if reason:
        os.replace(out, out + ".refused.png")
        raise ShotError("picture refused: %s. Kept as %s.refused.png" % (reason, out))
    return adapter, seconds, "" if reason is not None else "blank check NOT CHECKED (no Pillow)"


class Tree:
    """The working tree, or a temporary worktree of `rev`, with the environment to build in it."""

    def __init__(self, repo, rev=None):
        self.repo, self.rev, self.tmp = repo, rev, None
        cargo = kitconfig.cargo_root(repo)
        if not cargo:
            raise ShotError("no Cargo.toml found (set KIT_CARGO_ROOT)")
        self.env = kitconfig.target_dir()
        if rev is None:
            self.cargo = cargo
            self.commit = git(["rev-parse", "HEAD"], repo) or "?"
            self.dirty = bool(git(["status", "--porcelain", "--untracked-files=normal"], repo))
            return
        commit = git(["rev-parse", "--verify", rev + "^{commit}"], repo)
        if not commit:
            raise ShotError("no such commit: " + rev)
        self.commit, self.dirty = commit, False
        self.tmp = tempfile.mkdtemp(prefix="kit-shot-")
        tree = os.path.join(self.tmp, "tree")
        r = subprocess.run(["git", "worktree", "add", "--detach", tree, commit], cwd=repo, capture_output=True, text=True)
        if r.returncode != 0:
            shutil.rmtree(self.tmp, ignore_errors=True)
            raise ShotError("git worktree add failed: " + r.stderr.strip())
        top = git(["rev-parse", "--show-toplevel"], repo) or repo
        self.cargo = os.path.join(tree, os.path.relpath(os.path.realpath(cargo), os.path.realpath(top)))
        base = self.env.get("CARGO_TARGET_DIR") or os.path.join(cargo, "target")
        self.env["CARGO_TARGET_DIR"] = kitconfig.get("KIT_SHOT_TARGET_DIR") or os.path.join(os.path.abspath(base), "kit-at")

    def close(self):
        if self.tmp:
            subprocess.run(["git", "worktree", "remove", "--force", os.path.join(self.tmp, "tree")], cwd=self.repo,
                           capture_output=True)
            shutil.rmtree(self.tmp, ignore_errors=True)
            self.tmp = None


def sidecar(out, tree, name, spec, args, adapter, seconds, cmd):
    data = {"picture": os.path.basename(out), "view": name, "camera": spec.get("camera"), "commit": tree.commit,
            "dirty": tree.dirty, "state": args.state or spec.get("state"), "size": "%dx%d" % args.size,
            "settle": args.settle, "time": args.time or spec.get("time"), "hud": bool(args.hud or spec.get("hud")),
            "adapter": adapter, "seconds": seconds, "command": cmd,
            "taken": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def safe(name):
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in name).strip("._") or "view"


def specs(args, repo):
    named = load_views(repo)
    wanted = []
    for camera in args.camera:
        wanted.append(("camera_" + safe(camera.replace(",", "_")), {"camera": camera}))
    for name in args.views + args.view:
        spec = dict(named.get(name, {}))
        if not spec.get("camera"):
            spec.setdefault("view", name)
        if spec.get("state") and not os.path.isabs(spec["state"]):
            spec["state"] = os.path.join(repo, spec["state"])
        wanted.append((name, spec))
    return wanted


def pair(args, repo, cmd, wanted):
    try:
        from PIL import Image
    except ImportError:
        raise ShotError("--pair needs Pillow (pip install pillow)")
    if len(wanted) != 1:
        raise ShotError("--pair takes exactly one view")
    if not args.box:
        raise ShotError("--pair needs --box <todo box or report id>")
    name, spec = wanted[0]
    day = args.date or datetime.date.today().isoformat()
    review = os.path.join(repo, *kitconfig.get("KIT_HUMAN_REVIEW_DIR", "docs/human-review").split("/"))
    folder = os.path.join(review, day)
    os.makedirs(folder, exist_ok=True)
    box = safe(args.box)
    work = tempfile.mkdtemp(prefix="kit-pair-")
    info = {}
    try:
        for side, rev in (("before", args.pair), ("after", args.at)):
            tree = Tree(repo, rev)
            try:
                png = os.path.join(work, side + ".png")
                adapter, seconds, note = shoot(tree.cargo, tree.env, cmd, spec, png, args)
                jpg = os.path.join(folder, "%s-%s.jpg" % (box, side))
                with Image.open(png) as im:
                    im = im.convert("RGB")
                    if im.width != 1280:
                        im = im.resize((1280, max(1, round(im.height * 1280 / im.width))), Image.LANCZOS)
                    im.save(jpg, quality=78)
                sidecar(jpg, tree, name, spec, args, adapter, seconds, cmd)
                info[side] = tree.commit[:9] + (" + uncommitted changes" if tree.dirty else "")
            finally:
                tree.close()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    page = os.path.join(review, day + ".md")
    new = not os.path.exists(page)
    with open(page, "a", encoding="utf-8", newline="\n") as f:
        if new:
            f.write("# Human review: %s\n\nSee [README](README.md) for how this works.\n" % day)
        f.write("\n## %s\n\n%s\n\n**Changed:** <what changed, one or two lines> (before `%s`, after `%s`, view `%s`)\n\n"
                "| Before | After |\n|---|---|\n| ![before](%s/%s-before.jpg) | ![after](%s/%s-after.jpg) |\n\n"
                "*Claude: <look at both at full size, then write what is the same, what differs, what a still cannot show>*\n"
                % (args.box, args.title or "<the user's words for the box>", info["before"], info["after"], name,
                   day, box, day, box))
    print("PAIR %s" % os.path.relpath(page, repo))
    print("Now open both pictures, look at them, and fill the two <...> places in that entry.")


def fix_argv(argv):
    """`--camera -3,1,2,0,0` starts with '-', which argparse would read as an option."""
    out, i = [], 0
    while i < len(argv):
        if argv[i] == "--camera" and i + 1 < len(argv):
            out.append("--camera=" + argv[i + 1])
            i += 2
        else:
            out.append(argv[i])
            i += 1
    return out


def size_of(text):
    try:
        w, h = text.lower().split("x")
        return int(w), int(h)
    except ValueError:
        raise argparse.ArgumentTypeError("WxH, for example 1280x720")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("views", nargs="*")
    ap.add_argument("--view", action="append", default=[])
    ap.add_argument("--camera", action="append", default=[])
    ap.add_argument("--size", type=size_of, default=size_of(kitconfig.get("KIT_SHOT_SIZE", "1280x720")))
    ap.add_argument("--settle", type=int, default=kitconfig.get_int("KIT_SHOT_SETTLE", 8))
    ap.add_argument("--out")
    ap.add_argument("--state")
    ap.add_argument("--hud", action="store_true")
    ap.add_argument("--time")
    ap.add_argument("--at")
    ap.add_argument("--pair", metavar="REV_BEFORE")
    ap.add_argument("--box")
    ap.add_argument("--title")
    ap.add_argument("--date")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--timeout", type=int, default=kitconfig.get_int("KIT_SHOT_TIMEOUT_S", 900),
                    help="for one shot, the build included")
    args = ap.parse_args(fix_argv(list(sys.argv[1:] if argv is None else argv)))
    repo = kitconfig.repo_root()
    if args.state:
        args.state = os.path.abspath(args.state)
    try:
        if args.list:
            named = load_views(repo)
            for name in sorted(named):
                print("%-28s %s" % (name, named[name].get("camera") or "view " + named[name].get("view", name)))
            print("%d views in %s" % (len(named), os.path.relpath(views_path(repo), repo)))
            return 0
        wanted = specs(args, repo)
        if not wanted:
            ap.error("say what to look at: --view NAME, --camera x,y,z,yaw,pitch, or view names")
        cmd = kitconfig.get_cmd("KIT_SHOT_CMD")
        if not cmd:
            raise ShotError('KIT_SHOT_CMD is unset (kit.config.json), for example "cargo run --release -p game -- shot"')
        if args.pair:
            pair(args, repo, cmd, wanted)
            return 0
        single = args.out and args.out.lower().endswith(".png")
        if single and len(wanted) > 1:
            raise ShotError("--out is one file but there are several views: give a folder")
        folder = os.path.abspath(args.out if args.out and not single
                                 else os.path.join(repo, *kitconfig.get("KIT_SHOT_DIR", "docs/shots").split("/")))
        tree, failed = Tree(repo, args.at), 0
        try:
            for name, spec in wanted:
                out = os.path.abspath(args.out) if single else os.path.join(
                    folder, safe(name) + ("-" + tree.commit[:9] if args.at else "") + ".png")
                os.makedirs(os.path.dirname(out), exist_ok=True)
                try:
                    adapter, seconds, note = shoot(tree.cargo, tree.env, cmd, spec, out, args)
                except ShotError as e:
                    print("SHOT FAILED %s: %s" % (name, e))
                    failed += 1
                    continue
                sidecar(out, tree, name, spec, args, adapter, seconds, cmd)
                print("SHOT %s (%s%s, %s s%s)%s" % (out, tree.commit[:9], " dirty" if tree.dirty else "", seconds,
                                                  ", " + adapter if adapter else "", " " + note if note else ""))
        finally:
            tree.close()
        return 1 if failed else 0
    except ShotError as e:
        print("SHOT FAILED: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
