#!/usr/bin/env python3
"""
tools/index/generate-onboarding.py [--check] [--no-index]
Makes docs/generated/onboarding.md, the new agent's map of the repo, from the code itself: the prose from the template
(tools/index/onboarding-template.md), the code map from each source file's purpose line (its first `//!` line, or
`// Purpose: <one line>`) under the code roots, a folder at a time; the test helpers (files under a tests/ folder with no
#[test] in them) from theirs, with their public functions; and the tools, grouped by the tools/ sub-folder they live in, each with its command and what it's for, read from its
docstring or header comment. Run it after any change to these. Also remakes docs/generated/code-index.md (code_index.py) unless
--no-index, and docs/generated/todo-status.md when a todo file exists. --check writes nothing and fails if onboarding.md is out of
date. Exits 1 if a source file or helper has no purpose line, naming it.

The template's placeholders: {{project-name}}, {{code-map}}, {{test-helpers}}, {{tools-map}}, and {{console}} (the commands of a dev
console, only when KIT_CONSOLE_FILE is set; empty otherwise).

Settings (env var, else kit.config.json, else the default):
  KIT_CODE_ROOTS         ';'-separated code folders.                  default crates/, else src/, else the repo
  KIT_GENERATED_DIR      output folder under the repo root.           default docs/generated
  KIT_PROJECT_NAME       the name {{project-name}} becomes.           default the repo folder's name
  KIT_ONBOARDING_TEMPLATE the template file.                          default onboarding-template.md beside this script
  KIT_ONBOARDING_NOTES   optional JSON file (relative to the repo root): {"folder_notes": {"sim": "one line under the sim
                         heading"}, "tool_groups": [{"heading": "Engine", "note": "...", "tools": ["tools/engine/shot.py",
                         {"path": "tools/x.py", "usage": "python tools/x.py <arg>"}]}]}. Default none: folders get no note and
                         tools are grouped by their sub-folder of tools/. Tools a group list doesn't name go under "Other".
  KIT_TODO_FILE          the todo file todo-status.md is made from.   default todo.md (skipped when it doesn't exist)
  KIT_CONSOLE_FILE       optional Rust file with `register("name", "usage")` lines; lists them as {{console}}.   default none
  KIT_TOOL_LINE_MAX      longest "what it's for" for a tool before it is cut.   default 160
  KIT_TOOLS_DIR          the tools folder, relative to the repo root.  default tools
  KIT_GIT_TIMEOUT_S      seconds `git ls-files` may take.              default 60
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_index  # noqa: E402  (also puts kitconfig and rustlex on the path)
import kitconfig  # noqa: E402
import rustlex  # noqa: E402

REPO = code_index.REPO
CODE_ROOTS = code_index.code_roots()
GEN = code_index.generated_dir()
TEMPLATE = kitconfig.get("KIT_ONBOARDING_TEMPLATE") or os.path.join(HERE, "onboarding-template.md")
OUT = os.path.join(GEN, "onboarding.md")
GIT_TIMEOUT_S = kitconfig.get_int("KIT_GIT_TIMEOUT_S", 60)
TOOLS_DIR = kitconfig.get("KIT_TOOLS_DIR", "tools").strip("/\\")
#: Longest a tool's "what it's for" may run before it's cut at its first top-level colon, or else at a word.
TOOL_LINE = kitconfig.get_int("KIT_TOOL_LINE_MAX", 160)
SKIP_TOOLS = ("__pycache__", os.sep + "out" + os.sep, os.sep + "target" + os.sep)


def read_notes():
    """The optional KIT_ONBOARDING_NOTES JSON: (folder notes, tool groups)."""
    path = kitconfig.get("KIT_ONBOARDING_NOTES")
    if not path:
        return {}, []
    import json
    path = path if os.path.isabs(path) else os.path.join(REPO, path)
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        print(f"KIT_ONBOARDING_NOTES {path}: {e}", file=sys.stderr)
        return {}, []
    groups = []
    for g in data.get("tool_groups", []):
        entries = []
        for t in g.get("tools", []):
            entries.append((t, None) if isinstance(t, str) else (t["path"], t.get("usage")))
        groups.append((g.get("heading", "Tools"), g.get("note", ""), entries))
    return data.get("folder_notes", {}), groups


SOURCES = (".rs", ".wgsl")


def is_test_file(rel):
    return "/tests/" in "/" + rel or rel.endswith(("/tests.rs", "_tests.rs"))


def console_map():
    """The dev console's commands, from the Register("name", "usage") lines of KIT_CONSOLE_FILE (empty when it isn't set)."""
    path = kitconfig.get("KIT_CONSOLE_FILE")
    if not path:
        return ""
    path = path if os.path.isabs(path) else os.path.join(REPO, path)
    if not os.path.isfile(path):
        return ""
    reg = re.compile(r'(?i)register\(\s*"([\w-]+)"\s*,\s*(?:"((?:[^"\\]|\\.)*)"|([^,]+))')
    rows = []
    for m in reg.finditer(open(path, encoding="utf-8-sig", errors="replace").read()):
        name, usage, expr = m.group(1), m.group(2), m.group(3)
        usage = usage.replace('\\"', '"') if usage else f"(usage from `{expr.strip()}`)"
        rows.append(f"- `{name}`: {usage[:150] + ('…' if len(usage) > 150 else '')}")
    return "\n".join(rows)


STATUS_OUT = os.path.join(GEN, "todo-status.md")


def todo_status():
    """todo-status.md: every open box in the todo file by section, with its note's status word and who wrote it, so a builder
    finds its boxes without a script. A box with no note may still be built: the table says 'none', not 'not built'. Returns the
    counts, or None when there is no todo file. Layout read: `## 12a. Title` sections, `- [ ]` / `- [x]` boxes, notes written
    `*Built (who) ...*`, `*Partly ...*`, `*Not built ...*`, `*Skipped ...*`."""
    path = os.path.join(REPO, kitconfig.get("KIT_TODO_FILE", "todo.md"))
    if not os.path.isfile(path):
        return None
    lines = open(path, encoding="utf-8").read().split("\n")
    sec, rows, cur = "", [], None
    for l in lines:
        m = re.match(r"^#{2,3} (\d+[a-z]?)\. (.*)", l)
        if m:
            sec, cur = m.group(1) + " " + m.group(2).strip(), None
            continue
        b = re.match(r"^\s*- \[( |x)\] (.*)", l)
        if b:
            cur = {"sec": sec, "open": b.group(1) == " ", "text": b.group(2)}
            rows.append(cur)
        elif cur is not None and l.startswith("  "):
            cur["text"] += " " + l.strip()

    def status(t):
        notes = re.findall(r"\*(Built|Partly|Not built|Skipped)([^*]*)\*", t)
        if not notes:
            return "none", ""
        word, rest = notes[-1]
        if word == "Skipped" and "major feature" in rest.lower():
            word = "Skipped (feature)"
        who = re.match(r"\s*\(([^)]*)\)", rest)
        return word, who.group(1) if who else ""
    out = ["# Todo status", "",
           "*Made by `python tools/index/generate-onboarding.py` from the todo file: every open box, by section, with the status word"
           " of its last note and who wrote it. \"none\" means no note: the box may still be built (`git log -S` a few of its words)."
           " A box is ticked only when it's built and its tests have passed.*", ""]
    counts = {}
    by_sec = {}
    for r in rows:
        if not r["open"]:
            continue
        word, who = status(r["text"])
        counts[word] = counts.get(word, 0) + 1
        title = re.match(r"\*\*(.+?)\*\*", r["text"])
        name = (title.group(1) if title else r["text"])[:110].rstrip(".")
        by_sec.setdefault(r["sec"], []).append((word, who, name))
    out.append("Open boxes: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])) + ".")
    for s, items in by_sec.items():
        out += ["", f"## {s}", "", "| Status | By | Box |", "|---|---|---|"]
        out += [f"| {w} | {who} | {n.replace('|', '/')} |" for w, who, n in items]
    os.makedirs(GEN, exist_ok=True)
    with open(STATUS_OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    return counts


def sources():
    """[(path, name)] of every source file, the root's name in front when there are several roots."""
    found = []
    for root in CODE_ROOTS:
        for path in kitconfig.walk(root, SOURCES):
            rel = os.path.relpath(path, root).replace("\\", "/")
            if len(CODE_ROOTS) > 1:
                rel = os.path.basename(root.rstrip("/\\")) + "/" + rel
            found.append((path, rel))
    return found


def code_map(notes):
    """Every source file's purpose line, by top folder under its code root."""
    groups, missing = {}, []
    for path, rel in sources():
        if is_test_file(rel):
            continue
        p = rustlex.purpose(code_index.read(path))
        if p is None:
            missing.append(rel)
            continue
        folder = rel.split("/")[0] if "/" in rel else "(root)"
        groups.setdefault(folder, []).append((rel[len(folder) + 1:] if "/" in rel else rel, p))
    out = []
    for folder in sorted(groups, key=str.lower):
        out += ["### %s" % folder, ""]
        if folder in notes:
            out += [notes[folder], ""]
        out += ["- `%s`: %s" % (rel, p) for rel, p in sorted(groups[folder], key=lambda r: r[0].lower())]
        out.append("")
    return "\n".join(out).rstrip("\n"), missing


#: The word a command starts with (not "--python", Blender's option, which is a step inside a blender command).
INTERP = r"(?<![\w-])(?:python3?|bash|blender|cargo)\s"


def tool_head(path):
    """A tool's docstring, header comment or /// summary, as lines (stripped of their comment marks)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.read(6000).splitlines()
    lines = []
    if path.endswith(".py"):
        m = re.search(r'^\s*(?:#[^\n]*\n|\s)*(?:"""|\'\'\')(.*?)(?:"""|\'\'\')', "\n".join(head), re.S)
        lines = [l.rstrip() for l in (m.group(1).splitlines() if m else [])]
    if not lines:
        for l in head:
            s = l.strip()
            if s.startswith("#!") or (not s and not lines):
                continue
            if s.startswith("#"):
                lines.append(s[1:].rstrip())
            else:
                break
    # One logical line per command: a line ending in "\" or in " --" goes on with the next.
    joined = []
    for l in lines:
        if joined and (joined[-1].endswith("\\") or joined[-1].endswith(" --")):
            joined[-1] = joined[-1].rstrip("\\").rstrip() + " " + l.strip()
        else:
            joined.append(l)
    return joined


def own_name(rel):
    """The tool's name as its head writes it: its path, or its file name alone."""
    return re.compile(r"(?<![\w/-])(?:tools/(?:[\w-]+/)*)?" + re.escape(os.path.basename(rel)) + r"(?![\w])")


def is_command(rel, line):
    """A line of the head that's a command: it starts with python/bash/blender/cargo, or with the tool's own path."""
    s = line.strip()
    return bool(re.match(INTERP, s + " ") or s.startswith((rel, "Usage", "usage", "--")))


def tool_usage(rel, lines):
    """The tool's command, read from its head: the first line that runs it (python/bash/blender/cargo ... <itself>), or one
    that starts with its own path (given the interpreter its extension says). Trailing comments and asides are dropped."""
    own = own_name(rel)
    for l in lines:
        s = l.strip()
        if not own.search(s):
            continue
        m = re.search(INTERP + r"[^`\n]*", s)
        if m and own.search(m.group(0)):
            cmd = m.group(0)
        elif s.startswith(rel):
            cmd = ("python " if rel.endswith(".py") else "bash ") + s
        else:
            continue
        cmd = re.split(r"\s{3,}|\s{2,}(?=[#(])|\s#\s|\.\s+[A-Z]|:\s", cmd)[0].strip().rstrip(".:")
        return own.sub(rel, cmd, count=1)
    return ""


def tool_line(rel, lines):
    """What the tool is for: the first sentence of its head's first paragraph that isn't a command, with the asides naming a
    todo, a playtest, the user or a date dropped. A long one is cut at its first colon outside brackets (what comes after is
    the how), or else at a word."""
    para = []
    for l in lines:
        s = l.strip()
        if not s:
            if para:
                break
            continue
        if is_command(rel, s):
            if para:
                break
            continue
        para.append(s)
    text = " ".join(para).replace("e.g.", "e․g․").replace("i.e.", "i․e․")
    text = re.sub(r"\s*\((?:[^()]|\([^()]*\))*?(?:todo|playtest|the user|20\d\d-)(?:[^()]|\([^()]*\))*\)", "", text)
    cut = re.search(r"(?<=[a-z0-9\)\"'`])\.(\s|$)", text)
    if cut and cut.start() > 8:
        text = text[:cut.start() + 1]
    if len(text) > TOOL_LINE:
        depth = 0
        for i, c in enumerate(text):
            depth += (c in "([") - (c in ")]")
            if c == ":" and depth == 0 and 40 <= i and text[i + 1:i + 2] == " ":
                text = text[:i] + "."
                break
    if len(text) > TOOL_LINE:
        text = text[:TOOL_LINE].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    text = text.replace("e․g․", "e.g.").replace("i․e․", "i.e.")
    return text[:-1] + "." if text.endswith(":") else text


def committed_tools():
    """The tools' repo-relative paths: git's tracked .py/.sh files under the tools folder (so the map doesn't name someone's
    half-made script), or every one on disk when this isn't a git checkout."""
    try:
        r = subprocess.run(["git", "ls-files", TOOLS_DIR], cwd=REPO, capture_output=True, text=True, timeout=GIT_TIMEOUT_S)
        tracked = r.stdout.split() if r.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        tracked = []
    if not tracked:
        for d, _, names in os.walk(os.path.join(REPO, TOOLS_DIR)):
            tracked += [os.path.relpath(os.path.join(d, n), REPO).replace("\\", "/") for n in names]
    return {rel for rel in tracked
            if rel.endswith((".py", ".sh"))
            and not any(s in os.sep + os.path.join(REPO, rel) + os.sep for s in SKIP_TOOLS)
            and os.path.exists(os.path.join(REPO, rel))}


def auto_groups(tools):
    """One group per sub-folder of the tools folder (the folder's own files under "(root)")."""
    by = {}
    for rel in sorted(tools):
        parts = rel.split("/")[1:-1]
        by.setdefault(parts[0] if parts else "(root)", []).append((rel, None))
    return [(name, "", entries) for name, entries in sorted(by.items(), key=lambda kv: (kv[0] == "(root)", kv[0].lower()))]


def tools_map(groups):
    """The tools, each under its group, with its command and what it's for. `groups` is the notes file's tool groups; with none,
    one group per sub-folder. Returns the text and the problems: a group naming a tool that isn't there."""
    tools = committed_tools()
    if not groups:
        groups = auto_groups(tools)
    placed, problems, out = set(), [], []
    for head, note, entries in groups:
        block = []
        for rel, usage in entries:
            if rel not in tools:
                problems.append(f"the tool groups name {rel}, which isn't a committed tool")
                continue
            if rel in placed:
                problems.append(f"{rel} is in two tool groups")
            placed.add(rel)
            lines = tool_head(os.path.join(REPO, rel))
            usage = usage or tool_usage(rel, lines)
            what = tool_line(rel, lines)
            # An override in brackets is a note, not a command: a library or a script something else runs.
            shown = f"`{rel}` {usage}" if usage.startswith("(") else f"`{usage or rel}`"
            block.append(f"- {shown}" + (f": {what}" if what else ""))
        if block:
            out += [f"### {head}", ""] + ([note[0].upper() + note[1:], ""] if note else []) + block + [""]
    rest = sorted(tools - placed)
    if rest:
        out += ["### Other", ""]
        for rel in rest:
            lines = tool_head(os.path.join(REPO, rel))
            usage = tool_usage(rel, lines)
            what = tool_line(rel, lines)
            out.append(f"- `{usage or rel}`" + (f": {what}" if what else ""))
        out.append("")
    return "\n".join(out).rstrip("\n"), problems


def test_helpers():
    """The tests' shared helpers: a file under a tests/ folder with no #[test] in it (tests/common/mod.rs), with its public
    functions and types. Returns the section's text and the helper files with no purpose line."""
    groups, missing = {}, []
    for path, rel in sources():
        if not path.endswith(".rs") or not is_test_file(rel):
            continue
        text = code_index.read(path)
        if "#[test]" in text:
            continue
        p = rustlex.purpose(text)
        if not p:
            missing.append("tests: " + rel)
            continue
        names = [i["name"] for i in rustlex.items(text) if i["vis"] and i["kind"] in ("fn", "struct", "enum", "trait")]
        line = "- `%s`: %s" % (rel, p)
        if names:
            line += " " + ", ".join(names[:24]) + (", …" if len(names) > 24 else "") + "."
        groups.setdefault(rel.split("/")[0], []).append(line)
    out = []
    for folder in sorted(groups):
        out += ["### %s" % folder, ""] + groups[folder] + [""]
    return "\n".join(out).rstrip("\n"), missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-index", action="store_true")
    a = ap.parse_args()
    template = open(TEMPLATE, encoding="utf-8").read()
    notes, groups = read_notes()
    cmap, missing = code_map(notes)
    helpers, missing_helpers = test_helpers()
    missing += missing_helpers
    tmap, tool_problems = tools_map(groups)
    name = kitconfig.get("KIT_PROJECT_NAME") or os.path.basename(REPO.rstrip("/\\"))
    text = (template.replace("{{project-name}}", name).replace("{{code-map}}", cmap).replace("{{tools-map}}", tmap)
            .replace("{{test-helpers}}", helpers).replace("{{console}}", console_map()).rstrip("\n") + "\n")
    if missing:
        print("No purpose line (`//!` or `// Purpose:` first) in:\n  " + "\n  ".join(sorted(missing)))
    if tool_problems:
        print("Tools:\n  " + "\n  ".join(tool_problems))
    bad = bool(missing or tool_problems)
    if a.check:
        old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        print("onboarding.md is up to date" if old == text else "onboarding.md is OUT OF DATE: run tools/index/generate-onboarding.py")
        return 1 if old != text or bad else 0
    os.makedirs(GEN, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    counts = todo_status()
    if counts is not None:
        print(f"{code_index.repo_rel(STATUS_OUT)}: {counts}")
    print(f"onboarding.md: {len(text) // 1024} KB, {sum(1 for l in cmap.splitlines() if l.startswith('- '))} source files, "
          f"{sum(1 for l in helpers.splitlines() if l.startswith('- '))} test helpers, "
          f"{sum(1 for l in tmap.splitlines() if l.startswith('- '))} tools")
    if not a.no_index:
        sys.argv = [sys.argv[0]]
        code_index.main()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
