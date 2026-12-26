#!/usr/bin/env python3
"""
tools/index/code_index.py [--out docs/generated/code-index.md] [--private]
The project's Rust code at the level of items, for an agent that needs to know where something is without reading the
files: every struct, enum, trait, function, constant and module under the code roots, by folder and file, methods under
their type, with the first sentence of each one's /// docs and the test files that name each type. Re-run it after code
changes; it's made, not written, so it never goes stale by hand. Items with no `pub` are left out (they're found from
their public neighbours) unless --private; test code always is. A line reader (tools/rustlex.py), not a parser.

Settings (env var, else kit.config.json, else the default):
  KIT_CODE_ROOTS      ';'-separated code folders to index.                default crates/, else src/, else the repo
  KIT_TEST_ROOTS      ';'-separated folders whose files count as tests.   default: every tests/ folder and every file
                                                                          with a #[test] in it, under the code roots
  KIT_GENERATED_DIR   where the output goes, under the repo root.         default docs/generated
A relative root is taken from the repo root (the folder above tools/).
"""
import argparse
import os
import re
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402
import rustlex  # noqa: E402

REPO = os.path.dirname(_d)  # tools/kitconfig.py -> the repo root above tools/


def code_roots():
    return kitconfig.code_roots(REPO)


def generated_dir():
    return os.path.join(REPO, *kitconfig.get("KIT_GENERATED_DIR", "docs/generated").split("/"))


def repo_rel(path):
    return os.path.relpath(path, REPO).replace("\\", "/")


def read(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def rust_files():
    """[(path, shown name)] of every .rs file under the code roots."""
    roots = code_roots()
    found = []
    for root in roots:
        for p in kitconfig.walk(root, (".rs",)):
            rel = os.path.relpath(p, root).replace("\\", "/")
            found.append((p, rel if len(roots) == 1 else os.path.basename(root.rstrip("/\\")) + "/" + rel))
    return sorted(found, key=lambda t: t[1].lower())


def test_files():
    given = kitconfig.get_list("KIT_TEST_ROOTS")
    if given:
        return [p for r in given for p in kitconfig.walk(os.path.join(REPO, r), (".rs",))]
    return [p for p, shown in rust_files() if "tests/" in shown or re.search(r"#\[(cfg\(test\)|test)\]", read(p))]


def tests_naming():
    """Type name -> the test files that name it."""
    found = {}
    for path in test_files():
        for w in set(re.findall(r"\b[A-Z]\w+\b", rustlex.blank_out(read(path)))):
            found.setdefault(w, []).append(repo_rel(path))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(generated_dir(), "code-index.md"))
    ap.add_argument("--private", action="store_true")
    a = ap.parse_args()
    files = rust_files()
    tests = tests_naming()
    where = ", ".join("`" + repo_rel(r) + "`" for r in code_roots())
    out = ["# Code index", "",
           "*Made by `python tools/index/code_index.py`; don't edit by hand, re-run it. Every public item under %s, methods "
           "under their type, with the first sentence of each `///` doc (cut: open the file for the rest). Search it rather "
           "than reading it through: `grep -n \"struct Inventory\" docs/generated/code-index.md` finds a type, "
           "`grep -n \"add_item(\"` a function. Each type says the test files that name it (read them before changing it). "
           "`:line` opens the declaration.*" % where, ""]
    folder, count = None, 0
    for path, shown in files:
        everything = rustlex.items(read(path))
        # A method with no `pub` is shown only in a trait, where it is part of the contract.
        traits = {i["name"] for i in everything if i["kind"] == "trait"}
        its = [i for i in everything if not i["test"] and (a.private or i["vis"] or i["owner"] in traits)]
        if not its:
            continue
        top = shown.split("/")[0] if "/" in shown else "(root)"
        if top != folder:
            folder = top
            out += ["", "## %s" % folder, ""]
        out.append("### `%s` (%s)" % (shown, repo_rel(path)))
        note = rustlex.purpose(read(path))
        if note:
            out.append(note)
        for i in its:
            count += 1
            name = i["sig"] if i["kind"] == "fn" else i["name"]
            method = i["kind"] == "fn" and i["owner"]
            line = "%s- %s `%s%s` :%d%s" % ("  " if method else "", i["kind"], i["owner"] + "::" if method else "", name,
                                          i["line"], ": " + i["doc"] if i["doc"] else "")
            out.append(line)
            if i["kind"] in ("struct", "enum", "trait") and len(i["name"]) >= 4 and i["name"] in tests:
                named = tests[i["name"]]
                out.append("  - tests: " + ", ".join(named[:6]) + (" and %d more" % (len(named) - 6) if len(named) > 6 else ""))
        out.append("")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print("%d files, %d items -> %s (%d KB)" % (len(files), count, repo_rel(a.out), os.path.getsize(a.out) // 1024))


if __name__ == "__main__":
    sys.exit(main())
