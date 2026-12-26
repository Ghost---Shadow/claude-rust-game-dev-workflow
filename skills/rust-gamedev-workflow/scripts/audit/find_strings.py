"""Dumps every string literal in a project's Rust (not tests or developer tools) and sorts them, so player-readable text that
doesn't go through the localisation call can be found and moved there, and string-typed logic can be found and made enums.

Needs: Python 3.8+. A line scan, not a parser; run from the repository root.
    python find_strings.py                 # a summary
    python find_strings.py --csv OUT.csv   # every literal: file,line,kind,text,code
Settings (kitconfig: environment, then kit.config.json): KIT_CODE_ROOTS  the code folders (default crates/, else src/)
                        KIT_LOC_API    regex for the localisation call whose argument is a key
                                       (default: \b(tr|t|loc::get|loc::format|Loc::get|Loc::format)!?)
                        KIT_DEV_ONLY   regex of paths whose text only developers read
                                       (default: /tests/|/tools/|/benches/|/examples/|console|telemetry)

Kinds:
  key        the argument of the localisation call (already translated)
  dev        log and tracing macros, panics, asserts, expect, attributes, debug output
  path       asset paths, file names, URLs
  gpu        wgpu labels and shader entry points
  ident      single tokens with no spaces (ids, flags, save keys, cue names): logic, not text
  player     likely player-facing: words with spaces, sentence punctuation, or text handed to UI calls
  short      a lone word that may be player-facing (e.g. "Hull") on a line that draws UI
"""
import csv
import os
import re
import sys
from collections import Counter, defaultdict

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402
import rustlex  # noqa: E402

ROOT = os.getcwd()
LIT = re.compile(r'(?:\b(b?r#*|b))?"((?:[^"\\\n]|\\.)*)"')
UI_HINT = re.compile(r"(?i)\b(label|button|text|title|hint|tooltip|toast|banner|prompt|caption|subtitle|notice|say|heading|"
                     r"menu|draw_text|description)\w*!?\s*[(:=]")
DEV = re.compile(r"\b(log::\w+|tracing::\w+|trace|debug|info|warn|error|eprintln|println|panic|unreachable|todo|assert\w*|"
                 r"debug_assert\w*)!|\.expect\(|#!?\[")
KEY = re.compile(r"(?:" + kitconfig.get("KIT_LOC_API", r"\b(tr|t|loc::get|loc::format|Loc::get|Loc::format)!?") + r")\s*\(\s*&?$")
GPU = re.compile(r"\blabel\s*:\s*(Some\()?\s*$|entry_point\s*:\s*(Some\()?\s*$")
PATHISH = re.compile(r"^[\w\-]+(/[\w\-\.]+)+$|\.(png|jpg|wav|ogg|json|csv|txt|toml|ron|wgsl|glb|gltf|bin|save)$|^https?://|^assets/")
DEV_ONLY = re.compile(kitconfig.get("KIT_DEV_ONLY", r"/tests/|/tools/|/benches/|/examples/|console|telemetry"))


def classify(text, before, line, rel=""):
    if not text.strip():
        return "empty"
    if DEV_ONLY.search("/" + rel):
        return "devfile"
    if KEY.search(before):
        return "key"
    if GPU.search(before):
        return "gpu"
    if DEV.search(line):
        return "dev"
    if PATHISH.search(text):
        return "path"
    words = re.findall(r"[A-Za-z]{2,}", text)
    spaced = " " in text.strip() and len(words) >= 2
    if spaced or re.search(r"[.!?…:]\s*$", text) and words:
        return "player" if words else "ident"
    if re.fullmatch(r"[\w.\-:#/+]*", text):
        return "short" if words and UI_HINT.search(line) and re.search(r"[A-Za-z]{3,}", text) else "ident"
    return "player" if words and UI_HINT.search(line) else "ident"


def main():
    rows = []
    for root in kitconfig.code_roots(ROOT):
        for path in kitconfig.walk(root, (".rs",)):
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                source = f.read()
            code = rustlex.blank_out(source).split("\n")
            tests = rustlex.test_lines(code)
            for no, line in enumerate(source.split("\n")):
                if no in tests or line.lstrip().startswith("//"):
                    continue
                for m in LIT.finditer(line):
                    if code[no][m.start(2) - 1:m.start(2)] != '"':  # a quote inside a comment
                        continue
                    text = m.group(2)
                    rows.append((rel, no + 1, classify(text, line[:m.start()], line, rel), text, line.strip()[:200]))
    by_kind = Counter(r[2] for r in rows)
    print("literals by kind:", dict(by_kind.most_common()))
    per_file = defaultdict(int)
    for r in rows:
        if r[2] in ("player", "short"): per_file[r[0]] += 1
    print(f"\nfiles with likely player-facing literals: {len(per_file)}; top 25:")
    for f, c in sorted(per_file.items(), key=lambda x: -x[1])[:25]:
        print(f"  {c:4d}  {f}")
    print("\nsome player-facing ones:")
    for r in [r for r in rows if r[2] == "player"][:25]:
        print(f"  {r[0]}:{r[1]}  {r[3][:80]!r}")
    if "--csv" in sys.argv:
        out = sys.argv[sys.argv.index("--csv") + 1]
        with open(out, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f); w.writerow(["file", "line", "kind", "text", "code"]); w.writerows(rows)
        print(f"\nwritten {len(rows)} rows -> {out}")

if __name__ == "__main__":
    main()
