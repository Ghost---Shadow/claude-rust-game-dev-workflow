#!/usr/bin/env python3
"""A small line reader of Rust source, shared by the lint, the indexes and the audits. Not a parser: a declaration split
oddly over lines may come out short, never wrong about where it lives.

    python tools/rustlex.py file.rs     the items it finds (to check what the indexes will see)

  blank_out(text)     comments and the insides of literals turned to spaces, newlines kept
  test_lines(lines)   the line numbers inside #[test] / #[cfg(test)] items
  items(text)         fn, struct, enum, trait, const, static, type, mod, union, macro_rules: name, visibility, line,
                      signature, the impl or trait it sits in, the first sentence of its /// docs, whether it is test code
  purpose(text)       the file's purpose line: its first `//!` line, or `// Purpose:` / `-- Purpose:`
"""
import re
import sys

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


ITEM = re.compile(r"""^\s*(?P<vis>pub(?:\s*\([^)]*\))?\s+)?(?:(?:default|const(?=\s+(?:unsafe\s+|extern\s+)?(?:fn|unsafe|extern))
                      |async|unsafe|extern(?:\s+"[^"]*")?)\s+)*
                      (?P<kind>fn|struct|enum|trait|const|static|type|mod|union|macro_rules!)\s+(?:mut\s+)?(?P<name>\w+)""", re.X)
IMPL = re.compile(r"^\s*(?:unsafe\s+)?impl\b(?P<rest>.*)")


def sentence(doc):
    text = " ".join(doc)
    text = re.sub(r"\[`?([^\]`]+)`?\](\([^)]*\))?", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    cut = re.search(r"(?<=[a-z0-9\)\"'`])\.(\s|$)", text)
    if cut and cut.start() > 15:
        text = text[: cut.start() + 1]
    return text[:160] + ("…" if len(text) > 160 else "")


def impl_name(rest):
    """The type an `impl` line is for."""
    rest = rest.split("{")[0].split(" where ")[0].strip()
    if rest.startswith("<"):  # skip the generic parameters
        depth = 0
        for i, c in enumerate(rest):
            depth += (c == "<") - (c == ">" and rest[i - 1] != "-")
            if depth == 0:
                rest = rest[i + 1:].strip()
                break
    if " for " in rest:
        rest = rest.split(" for ", 1)[1].strip()
    m = re.match(r"(?:&\s*(?:'\w+\s+)?(?:mut\s+)?)?(?:dyn\s+)?([\w:]+)", rest)
    return m.group(1).split("::")[-1] if m else "?"


def items(text):
    code = blank_out(text).split("\n")
    raw = text.split("\n")
    tests = test_lines(code)
    found, stack, doc, depth = [], [], [], 0  # stack: (depth at which it opened, name, kind)
    pending = None
    for no, line in enumerate(code):
        s = raw[no].strip()
        if s.startswith("///") and not s.startswith("////"):
            doc.append(s[3:].strip())
            continue
        m = ITEM.match(line)
        im = IMPL.match(line)
        in_body = any(k == "fn" for _, _, k in stack)
        if m and not in_body:
            kind, name = m.group("kind").rstrip("!"), m.group("name")
            sig = s
            if kind == "fn":  # the signature, over as many lines as it takes (up to 8)
                parts = []
                for k in range(no, min(no + 8, len(code))):
                    cut = re.search(r"[{;]", code[k].split("->")[-1] if "->" in code[k] else code[k])
                    at = len(code[k]) - len(code[k].split("->")[-1]) if "->" in code[k] else 0
                    parts.append(raw[k][: at + cut.start()].strip() if cut else raw[k].strip())
                    if cut:
                        break
                sig = re.sub(r"\s+", " ", " ".join(parts)).replace("( ", "(").replace(", )", ")").strip()
                sig = re.sub(r"^.*?\bfn\s+", "", sig)
            owner = next((n for _, n, k in reversed(stack) if k in ("impl", "trait")), "")
            found.append({"kind": kind, "name": name, "vis": (m.group("vis") or "").strip(), "line": no + 1, "sig": sig,
                          "owner": owner, "doc": sentence(doc), "test": no in tests})
            if kind in ("fn", "trait", "mod"):
                pending = (name, kind)
        elif im and not in_body:
            pending = (impl_name(im.group("rest")), "impl")
        if s and not s.startswith(("#", "//")):
            doc = []
        for ch in line:
            if ch == "{":
                if pending:
                    stack.append((depth, pending[0], pending[1]))
                    pending = None
                depth += 1
            elif ch == "}":
                depth -= 1
                while stack and stack[-1][0] >= depth:
                    stack.pop()
            elif ch == ";" and pending and pending[1] in ("fn", "mod"):
                pending = None
    return found


def purpose(text):
    for line in text.lstrip("\ufeff").split("\n")[:12]:
        s = line.strip()
        m = re.match(r"(?://!|//\s*Purpose:|--\s*Purpose:)\s*(.+)", s)
        if m:
            return m.group(1).strip()
        if s and not s.startswith(("//", "--", "#!", "/*", "*")):
            return None
    return None


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig", errors="replace") as f:
        source = f.read()
    print("purpose:", purpose(source))
    for it in items(source):
        print("%5d %-6s %-6s %s%s%s" % (it["line"], it["vis"] or "-", it["kind"], it["owner"] + "::" if it["owner"] else "",
                                        it["name"], "  (test)" if it["test"] else ""))
