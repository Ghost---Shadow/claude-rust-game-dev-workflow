#!/usr/bin/env python3
"""Pictures through the project's own headless shot command.

    python tools/engine/shot.py --view shop_door                    a named view (views.json, or a name the game knows)
    python tools/engine/shot.py --camera 2,1.7,-3,45,10[,60]        x,y,z,yaw,pitch[,fov]; write --camera=-2,... for a
                                                                    west-of-origin x (or just give it: it is handled)
    python tools/engine/shot.py shop_door bench lineup-materials    several views in one start of the game, which
                                                                    loads once; repeat --view and --camera freely
    python tools/engine/shot.py --view bench --at HEAD~3            the same view as an older commit drew it
    python tools/engine/shot.py --view bench --pair main --box 4-2 [--title "..."]
                                  before (commit `main`) and after (the working tree) for docs/human-review/<date>/
    python tools/engine/shot.py --list                              the named views
    python tools/engine/shot.py --selftest                          the script's own checks
--pair also says how many pixels differ, and by how much at most.

A SCREEN, a prompt, full hands, a made-up state (for a game whose shot command takes --do): --do FILE (- is standard
input) drives the game before the picture. A line is a call of the game's own test or MCP tools, and `picture NAME` lines
take pictures on the way (NAME.png beside the last one). A refused line stops the run with its number. Alone, --do shows the
player's own view with the interface; after --view or --camera, that. --save FILE writes a save that --state takes. Give the
game a few console commands for what takes long to reach (open a page, fill the hands, a half-built thing).

    1.  printf 'console computer orders\n' | python tools/engine/shot.py --do - --out /tmp/pics/orders.png
    2.  walk.do:  console money 20000 / picture shop / press_key key=esc / go_to place=door / use
        python tools/engine/shot.py --do walk.do --out /tmp/pics        shop.png and walk.png
    3.  python tools/engine/shot.py --do walk.do --save half.sav --out /tmp/pics
    4.  python tools/engine/shot.py --state half.sav --view door --view hall        both pictures of half.sav
    5.  python tools/engine/shot.py --view door --state half.sav --view hall        door of half.sav, hall of a new game

--state, --hud and --time before the first --view, --camera, --do or name hold for all pictures; after one, for that
one only. --do and --save belong to one picture. A views.json entry may have "do": a file (from the repository's root)
or a list of lines.

  --size WxH (KIT_SHOT_SIZE, 1280x720)   --settle N frames (KIT_SHOT_SETTLE, 8)   --state SAVE   --hud   --time T
  --out FILE.png | DIR (default docs/shots/)

THE CONTRACT the game's binary has to meet. KIT_SHOT_CMD (for example "cargo run --release -p game -- shot") is run from
the cargo root with these arguments appended, and must render headless, write the PNG and exit 0:

    --camera x,y,z,yaw,pitch[,fov] | --view NAME   --size WxH   --settle N   --out FILE.png   [--state SAVE] [--hud] [--time T]

It may also take several pictures: each --camera or --view starts one, with its own --out, --state, --hud and --time
after it, and `PICTURE <seconds> <file>` on stdout for each written. A command without those lines is run once a picture.
Each picture has to be the same as when it is taken alone.

yaw 0 looks along +z, pitch positive looks down, angles in degrees. --settle N renders N frames before the picture so that
temporal effects converge. The same arguments on the same commit must give the same picture (fixed seed, fixed clock).
A line `ADAPTER <name>` on stdout is recorded: a picture from a software rasteriser says nothing about speed.

Beside each picture a FILE.json records the commit, whether the tree was dirty, the camera, state, size and command.
--at builds the commit in a temporary git worktree with its own target directory (KIT_SHOT_TARGET_DIR, else
<target>/kit-at), so it can never leave a stale binary for the working tree. A blank or near-uniform picture is refused.
Needs: Python 3.8+, git, Pillow (for the blank check and the pairs), the game's shot command.
"""
import argparse
import atexit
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


def picture_args(spec, out):
    """The words of the shot command for one picture. What follows its --camera, --view or --do is its own."""
    words = []
    if spec.get("camera"):
        words += ["--camera", spec["camera"]]
    elif spec.get("view"):
        words += ["--view", spec["view"]]
    if spec.get("do"):
        words += ["--do", spec["do"]]
    words += ["--out", out]
    if spec.get("state"):
        words += ["--state", spec["state"]]
    if spec.get("hud"):
        words.append("--hud")
    if spec.get("time"):
        words += ["--time", str(spec["time"])]
    if spec.get("save"):
        words += ["--save", spec["save"]]
    return words


def command(cmd, jobs, args):
    """One start of the shot command for `jobs`, a list of (spec, out)."""
    full = list(cmd) + ["--size", "%dx%d" % args.size, "--settle", str(args.settle)]
    for spec, out in jobs:
        full += picture_args(spec, out)
    return full


def seconds_of(stdout):
    """{path: seconds} from the `PICTURE <seconds> <path>` lines that a shot command says for each file."""
    found = {}
    for line in stdout.splitlines():
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[0] == "PICTURE":
            try:
                found[parts[2]] = float(parts[1])
            except ValueError:
                pass
    return found


def checked(out, args, adapter, seconds):
    """(adapter, seconds, note) for a written picture, or a ShotError when it is none."""
    reason = blank_reason(out, args.size)
    if reason:
        os.replace(out, out + ".refused.png")
        raise ShotError("picture refused: %s. Kept as %s.refused.png" % (reason, out))
    return adapter, seconds, "" if reason is not None else "blank check NOT CHECKED (no Pillow)"


def shoot(tree_cargo, env, cmd, jobs, args, extras=None):
    """Runs the shot command once for all of `jobs`; returns a list with (adapter, seconds, note) or a ShotError each.

    A command that knows only one picture a start (an older commit's, or another game's) says no PICTURE lines; the
    pictures are then taken one by one."""
    full = command(cmd, jobs, args)
    for _, out in jobs:
        if os.path.exists(out):
            os.remove(out)
    start = time.monotonic()
    limit = args.timeout * len(jobs)
    try:
        r = subprocess.run(full, cwd=tree_cargo, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=limit)
    except subprocess.TimeoutExpired:
        raise ShotError("the shot command ran past %d s (--timeout)" % limit)
    except OSError as e:
        raise ShotError("cannot run the shot command %r: %s" % (full[0], e))
    took = seconds_of(r.stdout)
    if len(jobs) > 1 and r.returncode == 0 and not took:
        print("This shot command takes one picture a start; taking them one by one.")
        results = []
        for job in jobs:
            try:
                results += shoot(tree_cargo, env, cmd, [job], args, extras)
            except ShotError as e:
                results.append(e)
        return results
    adapter = next((l[8:].strip() for l in r.stdout.splitlines() if l.startswith("ADAPTER ")), None)
    failure = "the shot command exited %d:\n%s" % (r.returncode, (r.stderr or r.stdout)[-2500:])
    results = []
    for _, out in jobs:
        seconds = took.get(out, round(time.monotonic() - start, 1))
        try:
            if r.returncode != 0 and out not in took:
                raise ShotError(failure)
            if not os.path.isfile(out):
                raise ShotError("the shot command exited 0 but wrote no %s" % out)
            results.append(checked(out, args, adapter, seconds))
        except ShotError as e:
            results.append(e)
    # The pictures of `picture NAME` lines, which only the command knows of.
    for out in took:
        if extras is not None and out not in [job[1] for job in jobs]:
            try:
                extras.append((out, checked(out, args, adapter, took[out])))
            except ShotError as e:
                extras.append((out, e))
    return results


def differ(a, b):
    """(pixels that differ, the most that any channel differs by) of two pictures of one size."""
    from PIL import ImageChops
    bands = ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).split()
    most = bands[0]
    for band in bands[1:]:
        most = ImageChops.lighter(most, band)
    counts = most.histogram()
    return most.size[0] * most.size[1] - counts[0], max(i for i, n in enumerate(counts) if n)


def difference_line(before, after):
    from PIL import Image
    with Image.open(before) as a, Image.open(after) as b:
        if a.size != b.size:
            return "the pictures differ in size: %dx%d and %dx%d" % (a.size + b.size)
        count, most = differ(a, b)
        total = a.size[0] * a.size[1]
    return "%d of %d pixels differ (%.2f%%), by at most %d of 255" % (count, total, 100.0 * count / total, most)


def selftest():
    from PIL import Image
    a = Image.new("RGB", (4, 2), (10, 20, 30))
    b = a.copy()
    assert differ(a, b) == (0, 0)
    b.putpixel((0, 0), (10, 27, 30))
    b.putpixel((3, 1), (7, 20, 31))
    assert differ(a, b) == (2, 7)
    assert seconds_of("ADAPTER x\nPICTURE 3.5 /a b.png\nPICTURE no /c.png\n") == {"/a b.png": 3.5}
    args = argparse.Namespace(size=(96, 54), settle=2)
    rest, shared, asked = split_pictures(["--state", "a", "--do", "w.do", "--save", "s", "--view=line", "--do", "x",
                                          "--out", "o", "--camera", "-1,2,3,0,0", "--hud", "hall", "--size", "96x54"])
    assert rest == ["--out", "o", "--size", "96x54"] and shared == {"state": os.path.abspath("a")}, (rest, shared)
    assert asked == [{"do": "w.do", "save": os.path.abspath("s")}, {"view": "line", "do": "x", "named": True},
                     {"camera": "-1,2,3,0,0", "hud": True}, {"view": "hall", "named": True}], asked
    assert picture_args({"do": "w.do", "state": "s"}, "a.png") == ["--do", "w.do", "--out", "a.png", "--state", "s"]
    full = command(["g"], [({"view": "line"}, "a.png"), ({"camera": "1,2,3,0,0", "hud": True, "state": "s"}, "b.png")], args)
    assert full == ["g", "--size", "96x54", "--settle", "2", "--view", "line", "--out", "a.png",
                    "--camera", "1,2,3,0,0", "--out", "b.png", "--state", "s", "--hud"], full
    print("SELFTEST OK")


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
            "dirty": tree.dirty, "state": spec.get("state"), "size": "%dx%d" % args.size,
            "settle": args.settle, "time": spec.get("time"), "hud": bool(spec.get("hud")), "do": spec.get("do"),
            "adapter": adapter, "seconds": seconds, "command": cmd,
            "taken": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def safe(name):
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in name).strip("._") or "view"


# Options of the script as a whole, each with one value.
GLOBAL = ("--size", "--settle", "--out", "--at", "--pair", "--box", "--title", "--date", "--timeout")


def split_pictures(argv):
    """(the script's own words, what holds for all pictures, what each picture says), in the order given."""
    rest, shared, asked = [], {}, []
    words = []
    for word in argv:
        words += word.split("=", 1) if word.startswith("--") and "=" in word else [word]
    words.reverse()
    open_to_do = False  # whether a --do still belongs to the last view or camera
    while words:
        word = words.pop()

        def value():
            if not words:
                raise ShotError(word + " wants a value")
            return words.pop()

        own = asked[-1] if asked else shared
        if word in ("--view", "--camera") or not word.startswith("-"):
            if word == "--camera":
                asked.append({"camera": value()})
            else:
                asked.append({"view": value() if word == "--view" else word, "named": True})
            open_to_do = True
        elif word == "--do":
            if not (asked and open_to_do):
                asked.append({})
            asked[-1]["do"] = value()
            open_to_do = False
        elif word == "--save":
            if not (asked and asked[-1].get("do")):
                raise ShotError("--save FILE goes after a --do")
            own["save"] = os.path.abspath(value())
        elif word == "--state":
            own["state"] = os.path.abspath(value())
        elif word == "--time":
            own["time"] = value()
        elif word == "--hud":
            own["hud"] = True
        else:
            rest.append(word)
            if word in GLOBAL:
                rest.append(value())
                open_to_do = open_to_do and word != "--out"
    return rest, shared, asked


def do_file(given, base, scratch):
    """The file of a picture's "do": a path, `-` for standard input, or a list of lines. (name, absolute path)."""
    if isinstance(given, list) or given == "-":
        handle, path = tempfile.mkstemp(suffix=".do", prefix="lines-", dir=scratch)
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            f.write(sys.stdin.read() if given == "-" else "\n".join(given) + "\n")
        return "stdin" if given == "-" else "lines", path
    return os.path.splitext(os.path.basename(given))[0], os.path.join(base, given)


def specs(shared, asked, repo, scratch):
    named = load_views(repo)
    wanted = []
    for own in asked:
        spec, base = {}, os.getcwd()
        if own.get("named"):
            name = own["view"]
            spec = dict(named.get(name, {}))
            if not spec.get("camera"):
                spec.setdefault("view", name)
            if spec.get("state"):
                spec["state"] = os.path.join(repo, spec["state"])
            if spec.get("do") and not own.get("do"):
                base = repo
        elif own.get("camera"):
            name = "camera_" + safe(own["camera"].replace(",", "_"))
        else:
            name = None
        spec.update(shared)
        spec.update((k, v) for k, v in own.items() if k not in ("view", "named"))
        if spec.get("do"):
            stem, spec["do"] = do_file(spec["do"], base, scratch)
            name = name or stem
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
                result = shoot(tree.cargo, tree.env, cmd, [(spec, png)], args)[0]
                if isinstance(result, ShotError):
                    raise result
                adapter, seconds, note = result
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
        difference = difference_line(os.path.join(work, "before.png"), os.path.join(work, "after.png"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    page = os.path.join(review, day + ".md")
    new = not os.path.exists(page)
    with open(page, "a", encoding="utf-8", newline="\n") as f:
        if new:
            f.write("# Human review: %s\n\nSee [README](README.md) for how this works.\n" % day)
        f.write("\n## %s\n\n%s\n\n**Changed:** <what changed, one or two lines> (before `%s`, after `%s`, view `%s`; %s)\n\n"
                "| Before | After |\n|---|---|\n| ![before](%s/%s-before.jpg) | ![after](%s/%s-after.jpg) |\n\n"
                "*Claude: <look at both at full size, then write what is the same, what differs, what a still cannot show>*\n"
                % (args.box, args.title or "<the user's words for the box>", info["before"], info["after"], name,
                   difference, day, box, day, box))
    print("PAIR %s" % os.path.relpath(page, repo))
    print("DIFF %s" % difference)
    print("Now open both pictures, look at them, and fill the two <...> places in that entry.")


def size_of(text):
    try:
        w, h = text.lower().split("x")
        return int(w), int(h)
    except ValueError:
        raise argparse.ArgumentTypeError("WxH, for example 1280x720")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", type=size_of, default=size_of(kitconfig.get("KIT_SHOT_SIZE", "1280x720")))
    ap.add_argument("--settle", type=int, default=kitconfig.get_int("KIT_SHOT_SETTLE", 8))
    ap.add_argument("--out")
    ap.add_argument("--at")
    ap.add_argument("--pair", metavar="REV_BEFORE")
    ap.add_argument("--box")
    ap.add_argument("--title")
    ap.add_argument("--date")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--timeout", type=int, default=kitconfig.get_int("KIT_SHOT_TIMEOUT_S", 900),
                    help="for one shot, the build included")
    try:
        rest, shared, asked = split_pictures(list(sys.argv[1:] if argv is None else argv))
    except ShotError as e:
        print("SHOT FAILED: %s" % e)
        return 1
    args = ap.parse_args(rest)
    repo = kitconfig.repo_root()
    if args.selftest:
        selftest()
        return 0
    try:
        if args.list:
            named = load_views(repo)
            for name in sorted(named):
                print("%-28s %s" % (name, named[name].get("camera") or "view " + named[name].get("view", name)))
            print("%d views in %s" % (len(named), os.path.relpath(views_path(repo), repo)))
            return 0
        scratch = tempfile.mkdtemp(prefix="kit-do-")
        atexit.register(shutil.rmtree, scratch, True)
        wanted = specs(shared, asked, repo, scratch)
        if not wanted:
            ap.error("say what to look at: --view NAME, --camera x,y,z,yaw,pitch, --do FILE, or view names")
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
            jobs = {}  # by file: a view asked for twice is taken once
            for name, spec in wanted:
                out = os.path.abspath(args.out) if single else os.path.join(
                    folder, safe(name) + ("-" + tree.commit[:9] if args.at else "") + ".png")
                os.makedirs(os.path.dirname(out), exist_ok=True)
                jobs[out] = (name, spec)
            extras = []
            results = shoot(tree.cargo, tree.env, cmd, [(spec, out) for out, (_, spec) in jobs.items()], args, extras)
            done = list(zip(jobs.items(), results))
            done += [((out, (os.path.splitext(os.path.basename(out))[0], {})), result) for out, result in extras]
            for (out, (name, spec)), result in done:
                if isinstance(result, ShotError):
                    print("SHOT FAILED %s: %s" % (name, result))
                    failed += 1
                    continue
                adapter, seconds, note = result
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
