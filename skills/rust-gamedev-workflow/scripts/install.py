#!/usr/bin/env python3
"""Copies this skill's tooling into a Rust game's repository. Never overwrites a file that already exists (it says "kept").

    python install.py <repo-root> [--samples] [--seeds] [--hooks] [--dry-run]

  <repo-root>      your game's repository (the folder that holds, or will hold, the cargo workspace and docs/)
  (always)         scripts/*  ->  <repo-root>/tools/*   (kitconfig.py, heavy.sh, engine/, hooks/, process/, index/,
                   search/, audit/, blender/, audio/, textures/, progress/)
                   a starter <repo-root>/kit.config.json with what can be read from the workspace (binary, crates, branch)
                   the kit's ignore lines added to <repo-root>/.gitignore, LF endings for tools/*.sh to .gitattributes
  --samples        also copy references/samples: docs/* -> <repo-root>/docs/*, todo*.md and playtest-issues.md -> the repo root,
                   claude/*.md -> .claude/agents/, workflows/*.js -> .claude/workflows/, references/art-and-taste.template.md -> docs/art-and-taste.md and
                   references/CLAUDE.md.template -> CLAUDE.md.template (adapt it and save it as CLAUDE.md)
  --seeds          split references/coordinator-seeds.md into one file per seed inside <repo-root>/docs/process/coordinator/ and write
                   the index there as README.md (the file the SessionStart hook, tools/hooks/checklists.py session, shows every
                   session). They are process documents in the repo, not private Claude memory files, so the agents, other
                   sessions and the user can all read them; if README.md already exists the index lines are printed for you to merge.
  --hooks          merge the hooks of references/samples/claude/settings.hooks.json into <repo-root>/.claude/settings.json,
                   keeping everything that is there
  --dry-run        say what would be done and change nothing
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
REFS = os.path.join(SKILL, "references")
DRY = False
IGNORE = [".claude/hook-state/", "tools/engine/review/runs/", "__pycache__/", "/dist/", "target/"]


def copy(src, dst):
    if os.path.exists(dst):
        print("kept   ", dst)
        return
    if not DRY:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    print("copied ", dst)


def copy_tree(src_root, dst_root, skip=()):
    for base, dirs, files in os.walk(src_root):
        dirs[:] = [d for d in dirs if d != "__pycache__" and os.path.join(base, d) not in skip]
        for f in files:
            src = os.path.join(base, f)
            if src in skip or f.endswith(".pyc"):
                continue
            copy(src, os.path.join(dst_root, os.path.relpath(src, src_root)))


def _front_matter(body):
    """(name, description, rest) of a seed block: its `---` front matter turned into a title and an italic description line."""
    lines = body
    name, desc = "", ""
    if lines and lines[0] == "---":
        end = lines.index("---", 1)
        for l in lines[1:end]:
            if l.startswith("name:"):
                name = l[5:].strip().strip('"')
            elif l.startswith("description:"):
                desc = l[12:].strip().strip('"').replace('\\"', '"')
        lines = lines[end + 1:]
    while lines and not lines[0].strip():
        lines = lines[1:]
    return name, desc, lines


def split_seeds(out_dir):
    lines = open(os.path.join(REFS, "coordinator-seeds.md"), encoding="utf-8").read().split("\n")
    if not DRY:
        os.makedirs(out_dir, exist_ok=True)
    i, n, index = 0, 0, []
    while i < len(lines):
        if lines[i].startswith("### ") and i + 1 < len(lines) and lines[i + 1] == "```markdown":
            slug = lines[i][4:].strip()
            j = i + 2
            while lines[j] != "```":
                j += 1
            name, desc, rest = _front_matter(lines[i + 2:j])
            text = "# %s\n\n%s\n\n%s\n" % ((name or slug).replace("-", " ").capitalize(), "*%s*" % desc if desc else "", "\n".join(rest))
            copy_text(text.replace("\n\n\n", "\n\n"), os.path.join(out_dir, slug + ".md"))
            n += 1
            i = j
        elif lines[i].startswith("## The ready index"):
            j = i
            while not lines[j].startswith("- ["):
                j += 1
            while j < len(lines) and lines[j].startswith("- ["):
                index.append(lines[j])
                j += 1
            i = j
        i += 1
    readme = os.path.join(out_dir, "README.md")
    if os.path.exists(readme):
        print("kept   ", readme)
        print("merge these index lines into it:")
        print("\n".join(index))
    else:
        copy_text("# The coordinator's own notes\n\n*What the main session alone needs: how the user wants Claude to work and talk with "
                  "them, their schedule and capacity, where the project stands. The SessionStart hook shows this index every session. "
                  "A new standing rule from the user goes into the matching checklist (`../checklists/`), into `docs/agents/"
                  "common-knowledge-and-mistakes.md` or an area's `knowledge.md` if agents need it, else into one of the files here; "
                  "never into private memory.*\n\n" + "\n".join(index) + "\n- [Checklists](../checklists/README.md) — one file per "
                  "moment, every item yes/no; hooks show them\n", readme)
    print("%d seeds written to %s" % (n, out_dir))


def copy_text(text, dst):
    if os.path.exists(dst):
        print("kept   ", dst)
        return
    if not DRY:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("wrote  ", dst)


def run_out(cmd, cwd):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def detect(repo):
    """What the starter kit.config.json can say from what is in the repository."""
    cfg = {"_about": "Settings for the kit's scripts. Environment variables of the same name win. See tools/README.md."}
    cargo = next((d for d in [repo] + sorted(os.path.join(repo, n) for n in os.listdir(repo))
                  if os.path.isfile(os.path.join(d, "Cargo.toml"))), None)
    cfg["KIT_PROJECT_NAME"] = os.path.basename(repo)
    branch = run_out(["git", "symbolic-ref", "--short", "-q", "HEAD"], repo)
    if branch and branch != "main":
        cfg["KIT_MAIN_BRANCH"] = branch
    if cargo and cargo != repo:
        cfg["KIT_CARGO_ROOT"] = os.path.relpath(cargo, repo).replace("\\", "/")
    try:  # --offline: the installer reads the workspace and downloads nothing
        data = json.loads(run_out(["cargo", "metadata", "--format-version", "1", "--no-deps", "--offline"], cargo) or "{}") \
            if cargo else {}
    except ValueError:
        data = {}
    bins, sims = [], []
    for p in data.get("packages", []):
        folder = os.path.relpath(os.path.dirname(p["manifest_path"]), os.path.realpath(repo)).replace("\\", "/")
        bins += [(t["name"], p["name"]) for t in p["targets"] if "bin" in t["kind"]]
        if p["name"].split("_")[-1].split("-")[-1] in ("sim", "core"):
            sims.append(folder)
    if bins:
        name, package = bins[0]
        cfg["KIT_GAME_BIN"] = name
        run = "cargo run --release -p %s --bin %s --" % (package, name)
        cfg["_hints"] = ("Once the binary has these subcommands, set: KIT_SHOT_CMD = '%s shot', KIT_REPLAY_CMD = '%s "
                         "replay', KIT_BENCH_CMD = '%s bench' (contracts: tools/engine/*.py).%s" % (run, run, run,
                         " Binaries found: " + ", ".join(b for b, _ in bins) if len(bins) > 1 else ""))
    for key in ("KIT_SHOT_CMD", "KIT_REPLAY_CMD", "KIT_BENCH_CMD"):
        cfg[key] = ""
    if sims:
        cfg["KIT_SIM_CRATES"] = sims
    return cfg


def merge_hooks(repo):
    """Adds the sample's hook entries to .claude/settings.json; an entry whose command is already there is left out."""
    path = os.path.join(repo, ".claude", "settings.json")
    with open(os.path.join(REFS, "samples", "claude", "settings.hooks.json"), encoding="utf-8") as f:
        new = json.load(f)["hooks"]
    settings = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                settings = json.load(f)
            hooks = settings.setdefault("hooks", {})
            assert isinstance(hooks, dict) and all(isinstance(v, list) for v in hooks.values())
        except (ValueError, AssertionError, AttributeError):
            print("FAILED  %s is not JSON of the expected shape: hooks NOT merged, the file is untouched" % path)
            return False
    hooks = settings.setdefault("hooks", {})
    added = 0
    for event, entries in new.items():
        have = {h.get("command") for e in hooks.get(event, []) for h in e.get("hooks", [])}
        for e in entries:
            if not all(h.get("command") in have for h in e["hooks"]):
                hooks.setdefault(event, []).append(e)
                added += 1
    if added and not DRY:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(settings, f, indent=2)
            f.write("\n")
    print("%s  %d hook entries added to %s" % ("merged " if added else "kept   ", added, path))
    return True


def ignore_lines(repo):
    path = os.path.join(repo, ".gitignore")
    text = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            text = f.read()
    have = {l.strip().strip("/") for l in text.splitlines()}
    missing = [l for l in IGNORE if l.strip("/") not in have]
    if missing and not DRY:
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(("" if not text or text.endswith("\n") else "\n") + "# the game-dev kit\n" + "\n".join(missing) + "\n")
    if missing:
        print("appended %s: %s" % (path, " ".join(missing)))


def attribute_lines(repo):
    """A checkout on Windows with core.autocrlf would give the shell scripts CRLF endings, and bash refuses those."""
    path = os.path.join(repo, ".gitattributes")
    line = "tools/**/*.sh text eol=lf"
    text = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            text = f.read()
    if line in text.splitlines():
        return
    if not DRY:
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(("" if not text or text.endswith("\n") else "\n") + line + "\n")
    print("appended %s: %s" % (path, line))


def main(argv):
    global DRY
    args = argv[1:]
    known = {"--samples", "--seeds", "--hooks", "--dry-run"}
    if not args or args[0].startswith("-") or set(args[1:]) - known:
        print(__doc__)
        return 2
    repo = os.path.abspath(args[0])
    if not os.path.isdir(repo):
        print("no such folder: " + repo)
        return 1
    DRY = "--dry-run" in args
    copy_tree(HERE, os.path.join(repo, "tools"), skip={os.path.join(HERE, "install.py")})
    copy_text(json.dumps(detect(repo), indent=2) + "\n", os.path.join(repo, "kit.config.json"))
    ignore_lines(repo)
    attribute_lines(repo)
    if "--samples" in args:
        s = os.path.join(REFS, "samples")
        copy_tree(os.path.join(s, "docs"), os.path.join(repo, "docs"))
        for f in os.listdir(s):
            if f.endswith(".md"):
                copy(os.path.join(s, f), os.path.join(repo, f))
        copy_tree(os.path.join(s, "claude"), os.path.join(repo, ".claude", "agents"),
                  skip={os.path.join(s, "claude", "settings.hooks.json")})
        copy_tree(os.path.join(s, "workflows"), os.path.join(repo, ".claude", "workflows"))
        copy(os.path.join(REFS, "art-and-taste.template.md"), os.path.join(repo, "docs", "art-and-taste.md"))
        copy(os.path.join(REFS, "CLAUDE.md.template"), os.path.join(repo, "CLAUDE.md.template"))
    if "--seeds" in args:
        split_seeds(os.path.join(repo, "docs", "process", "coordinator"))
    ok = merge_hooks(repo) if "--hooks" in args else True
    if DRY:
        print("dry run: nothing was changed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
