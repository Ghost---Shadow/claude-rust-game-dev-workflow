#!/usr/bin/env python3
"""A fast lint for a deterministic simulation crate: the slips that make two runs of the same inputs differ, or that
take the game down, seen in seconds.

    python tools/engine/sim_lint.py                 the crates of KIT_SIM_CRATES
    python tools/engine/sim_lint.py crates/sim      these crate folders
    python tools/engine/sim_lint.py --selftest

It reads text: it is NOT the compiler and proves nothing. A clean run means "nothing on this list was found"; that the
simulation is deterministic is shown by tools/engine/replay.py.

  deps    a dependency outside the listed crates (its behaviour, and its version bumps, are in your replays)
  unsafe  `unsafe`
  float   float transcendentals from std (sin, exp, powf ...): their last bits differ between platforms and builds;
          use your own math module
  hash    HashMap/HashSet: iteration order differs from run to run; use a Vec or a BTreeMap
  clock   Instant, SystemTime: the simulation's time is its tick count
  thread  threads and thread_local: the order of their results is not fixed
  panic   unwrap, expect and panicking macros outside tests

A line is excused by a comment on it or on the line above that gives a reason:   // sim-ok: <why>

Settings (environment, else kit.config.json):
  KIT_SIM_CRATES      crate folders, from the repo root
  KIT_SIM_ALLOW_DEPS  dependency names that are fine
  KIT_SIM_RULES       the rules in force   default deps;unsafe;float;hash;clock;thread;panic
  KIT_SIM_DENY        more words to refuse, e.g. dyn;Rc
Exit 0 clean, 1 findings, 2 nothing to read. Needs: Python 3.8+.
"""
import os
import re
import sys
import tempfile

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402

DEFAULT_RULES = "deps;unsafe;float;hash;clock;thread;panic"
EXCUSE = re.compile(r"//\s*sim-ok\s*:\s*\S")
RULES = {  # name -> [(pattern, what to say, also in tests)]
    "unsafe": [(r"\bunsafe\b", "`unsafe` in the simulation", True)],
    "float": [(r"(\.|\bf(32|64)::)(sin|cos|tan|asin|acos|atan|atan2|sin_cos|sinh|cosh|tanh|exp|exp2|exp_m1|ln|ln_1p|log|"
               r"log2|log10|powf|powi|hypot|cbrt)\s*\(",
               "std float maths differs in its last bits between platforms: use the crate's own math functions", False)],
    "hash": [(r"\bHash(Map|Set)\b", "HashMap/HashSet: iteration order differs between runs; use a Vec or a BTreeMap", True)],
    "clock": [(r"\b(Instant|SystemTime)\b", "wall clock in the simulation: count ticks instead", False)],
    "thread": [(r"\bstd::thread\b|\bthread::(spawn|scope)\b|\bthread_local!|\brayon\b|\.par_(iter|chunks|bridge)\w*",
                "threads in the simulation: the order of their results is not fixed", False)],
    "panic": [(r"\.(unwrap|expect)\s*\(", "unwrap/expect outside tests: handle the case", False),
              (r"\b(panic|unreachable|todo|unimplemented)!", "a panic outside tests takes the game down", False)],
}


def blank_out(text):
    """The source with comments and the insides of string and char literals turned to spaces (newlines kept), so that
    no rule fires on prose."""
    out = list(text)
    i, n = 0, len(text)

    def wipe(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            wipe(i, j)
            i = j
        elif text.startswith("/*", i):
            depth, j = 1, i + 2
            while j < n and depth:
                if text.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif text.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            wipe(i, j)
            i = j
        elif c == "r" and re.match(r'r#*"', text[i:i + 12]) and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")
                                                               or (text[i - 1] in "bc")):
            hashes = len(re.match(r'r(#*)"', text[i:]).group(1))
            start = i + 2 + hashes
            j = text.find('"' + "#" * hashes, start)
            j = n if j < 0 else j
            wipe(start, j)
            i = j + 1 + hashes
        elif c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            wipe(i + 1, j)
            i = j + 1
        elif c == "'":
            m = re.match(r"'(\\[^']+|[^'\\\n])'", text[i:i + 14])
            if m:
                wipe(i + 1, i + len(m.group(0)) - 1)
                i += len(m.group(0))
            else:  # a lifetime
                i += 1
        else:
            i += 1
    return "".join(out)


def test_lines(code_lines):
    """The line numbers (from 0) inside an item marked #[test] or #[cfg(test)]."""
    inside, pending, depth, until = set(), False, 0, []
    for no, line in enumerate(code_lines):
        if re.search(r"#\s*\[\s*(test\b|cfg\s*\(\s*test\s*\))", line):
            pending = True
        if pending or until:
            inside.add(no)
        for ch in line:
            if ch == "{":
                if pending:
                    until.append(depth)
                    pending = False
                depth += 1
            elif ch == "}":
                depth -= 1
                if until and depth == until[-1]:
                    until.pop()
            elif ch == ";" and pending and depth >= 0 and not until:
                pending = False  # `#[cfg(test)] mod tests;` or a `use`
    return inside


def lint_source(path, text, rules, deny):
    code = blank_out(text)
    lines, raw = code.split("\n"), text.split("\n")
    name = os.path.basename(path)
    tests = test_lines(lines)
    test_file = name == "tests.rs" or name.endswith("_tests.rs")
    found = []
    for no, line in enumerate(lines):
        if EXCUSE.search(raw[no]) or (no and EXCUSE.search(raw[no - 1])):
            continue
        for group in rules:
            for pattern, message, in_tests in RULES.get(group, []):
                if (in_tests or not (test_file or no in tests)) and re.search(pattern, line):
                    found.append((path, no + 1, group, message))
        for word in deny:
            if re.search(r"\b%s\b" % re.escape(word), line):
                found.append((path, no + 1, "deny", "`%s` is on this project's refused list (KIT_SIM_DENY)" % word))
    return found


def dependencies(manifest):
    """[(line number, name)] of the [dependencies] and [build-dependencies] of a Cargo.toml (dev-dependencies are not
    part of what ships)."""
    found, section = [], ""
    with open(manifest, encoding="utf-8") as f:
        for no, line in enumerate(f, 1):
            s = line.strip()
            head = re.match(r"^\[+([^\]]+)\]+", s)
            if head:
                section = head.group(1).strip()
                one = re.match(r"(?:target\..*\.)?(?:build-)?dependencies\.([\w-]+)$", section)
                if one:
                    found.append((no, one.group(1), line))
                continue
            if re.match(r"(?:target\..*\.)?(?:build-)?dependencies$", section):
                m = re.match(r'^"?([\w-]+)"?\s*[.=]', s)
                if m:
                    found.append((no, m.group(1), line))
    return found


def package_name(crate):
    try:
        with open(os.path.join(crate, "Cargo.toml"), encoding="utf-8") as f:
            m = re.search(r'^\[package\][^\[]*?^name\s*=\s*"([^"]+)"', f.read(), re.M | re.S)
        return m.group(1) if m else None
    except OSError:
        return None


def lint(crates, rules, deny, allow):
    found, files = [], 0
    allow = set(allow) | {package_name(c) for c in crates}
    for crate in crates:
        manifest = os.path.join(crate, "Cargo.toml")
        if "deps" in rules and os.path.isfile(manifest):
            for no, name, line in dependencies(manifest):
                if name not in allow and not EXCUSE.search(line.replace("#", "//", 1)):
                    found.append((manifest, no, "deps", "dependency `%s` in a simulation crate (KIT_SIM_ALLOW_DEPS if "
                                  "it is deterministic)" % name))
        src = os.path.join(crate, "src")
        for path in kitconfig.walk(src if os.path.isdir(src) else crate, (".rs",)):
            files += 1
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                found += lint_source(path, f.read(), rules, deny)
    return found, files


def selftest():
    good = ('//! Ledger.\npub fn f(v: &[u32]) -> u32 {\n'
            '    let s = "unsafe HashMap .unwrap()"; // unsafe, Instant\n    let c = \'"\';\n'
            '    let r = r#"thread::spawn .sin()"#;\n    my::math::sin(1.0);\n    v.first().copied().unwrap_or(0)\n}\n'
            '/* panic!() /* nested */ HashSet */\n'
            '#[cfg(test)]\nmod tests {\n    #[test]\n    fn t() { Some(1).unwrap(); assert!(1.0f32.sin() < 1.0); }\n}\n')
    bad = ("use std::time::Instant;\nfn t() { std::thread::spawn(|| 1); }\n"
           "fn f<'a>(x: &'a f32) -> f32 {\n    let y: Option<u8> = None; y.unwrap();\n    f32::sin(*x) + x.powf(2.0)\n}\n"
           "// sim-ok: the table is built once and only read\nfn g() { unsafe {} }\n"
           "use std::collections::HashMap;\nfn h() { Some(1).expect(\"no\"); }\n// sim-ok:\nfn i() { panic!() }\n")
    with tempfile.TemporaryDirectory() as tmp:
        for name, body, deps in (("good", good, "[dev-dependencies]\nrand = \"1\"\n"),
                                 ("bad", bad, "[dependencies]\nrand = { version = \"1\" }\ngood = { path = \"../good\" }\n")):
            os.makedirs(os.path.join(tmp, name, "src"))
            with open(os.path.join(tmp, name, "Cargo.toml"), "w") as f:
                f.write('[package]\nname = "%s"\n%s' % (name, deps))
            with open(os.path.join(tmp, name, "src", "lib.rs"), "w") as f:
                f.write(body)
        rules = DEFAULT_RULES.split(";")
        clean, _ = lint([os.path.join(tmp, "good")], rules, [], [])
        found, _ = lint([os.path.join(tmp, "good"), os.path.join(tmp, "bad")], rules, [], [])
    got = sorted((r, n) for _, n, r, _ in found)
    want = sorted([("deps", 4), ("clock", 1), ("thread", 2), ("panic", 4), ("float", 5), ("hash", 9), ("panic", 10),
                   ("panic", 12)])
    if clean or got != want:
        print("selftest FAILED\n clean crate: %s\n got:  %s\n want: %s" % (clean, got, want))
        return 1
    print("selftest ok: %d planted slips found, the clean crate passes" % len(want))
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    repo = kitconfig.repo_root()
    crates = [os.path.abspath(a) for a in argv] or [os.path.join(repo, c) for c in kitconfig.get_list("KIT_SIM_CRATES")]
    missing = [c for c in crates if not os.path.isdir(c)]
    if not crates or missing:
        print("SIM LINT NOT RUN: %s" % ("no such folder: " + ", ".join(missing) if missing
                                        else "set KIT_SIM_CRATES or name crate folders"))
        return 2
    found, files = lint(crates, kitconfig.get_list("KIT_SIM_RULES", DEFAULT_RULES), kitconfig.get_list("KIT_SIM_DENY"),
                        kitconfig.get_list("KIT_SIM_ALLOW_DEPS"))
    for path, line, rule, message in found:
        print("%s:%d: error: [sim-%s] %s" % (os.path.relpath(path, repo).replace("\\", "/"), line, rule, message))
    if not files:
        print("SIM LINT NOT RUN: no .rs file in those folders")
        return 2
    print("SIM LINT %s: %d findings in %d files of %d crates (a text lint; replay.py is the proof of determinism)"
          % ("FAILED" if found else "OK", len(found), files, len(crates)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
