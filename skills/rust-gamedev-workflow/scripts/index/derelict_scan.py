#!/usr/bin/env python3
"""
tools/index/derelict_scan.py [--out docs/generated/derelict.json]
The derelict-code sweep: every public struct, enum, trait and free function under the code roots with the files that name
it outside its own (and whether only tests do); and, when a lines file is set, its keys that no code or data names, a key
built at runtime (format!("item.{id}")) counted as read for its whole family. The compiler's dead_code warning already
covers private items and a binary's own; this covers what `pub` hides from it. Read-only. Leads, not verdicts: a type
reached only through a trait object, a macro or its own file can still be live.
Writes JSON: {"types": [...], "unused_keys": [...], "prefixes": [...]}.

Settings (env var, else kit.config.json, else the default):
  KIT_CODE_ROOTS      ';'-separated code folders.                          default crates/, else src/, else the repo
  KIT_LINES_FILE      optional CSV of player-facing strings, first column the key (header row first), e.g. assets/text/en.csv.
                      Unset or missing: the unused-keys part is skipped. A relative path is taken from the repo root.
  KIT_GENERATED_DIR   where the JSON goes, under the repo root.            default docs/generated
"""
import argparse
import json
import os
import re
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import code_index  # noqa: E402
import kitconfig  # noqa: E402
import rustlex  # noqa: E402

REPO = code_index.REPO


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(code_index.generated_dir(), "derelict.json"))
    out = ap.parse_args().out
    texts = {p: code_index.read(p) for p, _ in code_index.rust_files()}
    code = {p: rustlex.blank_out(t) for p, t in texts.items()}
    tokens = {p: set(re.findall(r"\b[A-Za-z_]\w*\b", c)) for p, c in code.items()}
    found = {}
    for p, t in texts.items():
        for i in rustlex.items(t):
            if i["vis"] == "pub" and not i["test"] and not i["owner"] and i["kind"] in ("struct", "enum", "trait", "fn") \
                    and i["name"] != "main":
                found.setdefault(i["name"], {"kind": i["kind"], "files": set()})["files"].add(p)

    def is_test(p):
        return "/tests/" in code_index.repo_rel(p) or p.endswith("tests.rs")

    rows = []
    for name, t in sorted(found.items()):
        refs = [p for p in code if p not in t["files"] and name in tokens[p]]
        rows.append({"name": name, "kind": t["kind"], "files": sorted(code_index.repo_rel(p) for p in t["files"]),
                     "refs": len(refs), "ref_files": [code_index.repo_rel(p) for p in refs[:8]],
                     "ref_only_tests": bool(refs) and all(is_test(p) for p in refs)})

    unused, prefixes = [], set()
    lines = kitconfig.get("KIT_LINES_FILE")
    lines = os.path.join(REPO, lines) if lines else None
    if lines and os.path.isfile(lines):
        keys = re.findall(r"^([A-Za-z0-9_][A-Za-z0-9_.\-]*),", code_index.read(lines), flags=re.M)[1:]
        literals = set()
        for t in texts.values():
            literals.update(m.group(1) for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', t))
        for p in kitconfig.walk(REPO, (".json", ".toml", ".ron", ".txt", ".wgsl")):
            if os.path.realpath(p) != os.path.realpath(lines):
                literals.update(re.findall(r"\b[a-z][a-z0-9_]*\.[A-Za-z0-9_]+\b", code_index.read(p)))
        for lit in literals:
            m = re.match(r"^([a-z][a-z0-9_]*\.[A-Za-z0-9_]*)", lit)
            if m:
                rest = lit[len(m.group(1)):]
                if rest.startswith("{") or (rest == "" and lit.endswith(("_", "."))):
                    prefixes.add(m.group(1))
        unused = [k for k in keys if k not in literals and not any(k.startswith(pf) for pf in prefixes)]
    else:
        print("(no KIT_LINES_FILE: unused-keys part skipped)")

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"types": rows, "unused_keys": unused, "prefixes": sorted(prefixes)}, f, indent=1)
    dead = [r["name"] for r in rows if not r["refs"]]
    print("public items %d, named nowhere else %d%s, unused keys %d -> %s"
          % (len(rows), len(dead), ": " + ", ".join(dead[:12]) if dead else "", len(unused), code_index.repo_rel(out)))


if __name__ == "__main__":
    main()
