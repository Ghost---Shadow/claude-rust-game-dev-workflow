#!/usr/bin/env python3
"""Makes an asset index: every model, texture, material, sound, shader and font under the asset folders, with its size and
what names it.

Needs: Python 3.8+. A plain scan. Use: python asset_index.py [--out docs/generated/asset-index.md] [--check]
"Named by" are the source and data files whose text holds the asset's path from the asset folder, its file name, or a
folder of it ending in "/" (a name built at run time). An asset nothing names is flagged UNUSED; one named only by other
unused assets is flagged "unused (only by unused)"; one only tests name says so. A path built wholly at run time isn't
seen, so check an UNUSED one before deleting it. --check writes nothing and fails if the file is out of date.

Settings (env var, else kit.config.json, else the default):
  KIT_ASSET_ROOTS    ';'-separated asset folders, from the repo root.      default assets (and every crates/*/assets)
  KIT_GENERATED_DIR  where the output goes.                                default docs/generated
"""
import argparse
import os
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402

REPO = os.path.dirname(_d)
KINDS = [
    ("Models", (".glb", ".gltf", ".obj", ".fbx", ".blend", ".mesh")),
    ("Textures", (".png", ".jpg", ".jpeg", ".ktx2", ".dds", ".tga", ".exr", ".hdr", ".bmp", ".svg")),
    ("Materials", (".material", ".mat.ron", ".mat.json", ".mat.toml")),
    ("Sounds", (".ogg", ".wav", ".mp3", ".flac")),
    ("Shaders", (".wgsl", ".glsl", ".hlsl", ".spv")),
    ("Fonts", (".ttf", ".otf")),
]
TEXT = (".rs", ".toml", ".json", ".ron", ".wgsl", ".glsl", ".hlsl", ".gltf", ".mtl", ".material", ".txt", ".csv", ".yaml",
        ".yml", ".html", ".js")


def rel(path):
    return os.path.relpath(path, REPO).replace("\\", "/")


def asset_roots():
    given = kitconfig.get_list("KIT_ASSET_ROOTS")
    if given:
        return [os.path.join(REPO, g) for g in given]
    crates = os.path.join(REPO, "crates")
    found = [os.path.join(REPO, "assets")]
    if os.path.isdir(crates):
        found += [os.path.join(crates, c, "assets") for c in sorted(os.listdir(crates))]
    return [f for f in found if os.path.isdir(f)]


def kind_of(path):
    low = path.lower()
    for kind, ends in KINDS:
        if low.endswith(ends):
            return kind
    return None


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%d %s" % (n, unit) if unit == "B" else "%.1f %s" % (n, unit)
        n /= 1024.0


def build(out):
    assets = []  # (path, path from its asset root)
    for root in asset_roots():
        for base, dirs, files in os.walk(root):
            dirs.sort()
            for f in sorted(files):
                p = os.path.join(base, f)
                if kind_of(p):
                    assets.append((p, os.path.relpath(p, root).replace("\\", "/")))
    generated = os.path.join(REPO, *kitconfig.get("KIT_GENERATED_DIR", "docs/generated").split("/"))
    texts = {}
    for p in kitconfig.walk(REPO, TEXT):
        if not rel(p).startswith(("docs/", "tools/")) and not p.startswith(generated) and os.path.getsize(p) < 4_000_000:
            with open(p, encoding="utf-8", errors="replace") as f:
                texts[p] = f.read().replace("\\\\", "/")
    named = {}
    for path, inner in assets:
        name = os.path.basename(path)
        folder = inner.rsplit("/", 1)[0] + "/" if "/" in inner else None
        users = []
        for p, t in texts.items():
            if p != path and (inner in t or ('"%s"' % name) in t or "/" + name in t
                              or (folder and p.endswith(".rs") and ('%s"' % folder in t or folder + "{" in t))):
                users.append(p)
        named[path] = users
    asset_paths = {p for p, _ in assets}
    live = {p for p, _ in assets if any(u not in asset_paths for u in named[p])}
    grew = True
    while grew:
        more = {p for p in asset_paths - live if any(u in live for u in named[p])}
        grew = bool(more)
        live |= more
    rows, unused = {}, 0
    for path, inner in assets:
        users = [rel(u) for u in named[path]]
        flag = ""
        if path not in live:
            flag = " **UNUSED**" if not users else " **unused (only by unused)**"
            unused += 1
        elif users and all("/tests/" in "/" + u for u in users):
            flag = " (only tests)"
        line = "- `%s` %s%s" % (os.path.basename(path), human(os.path.getsize(path)), flag)
        if users:
            line += ": " + ", ".join("`%s`" % u for u in users[:4]) + (" and %d more" % (len(users) - 4) if len(users) > 4 else "")
        rows.setdefault(kind_of(path), {}).setdefault(rel(os.path.dirname(path)), []).append(line)
    total = sum(os.path.getsize(p) for p, _ in assets)
    text = ["# Asset index", "",
            "*Made by `python tools/index/asset_index.py`: don't edit by hand, re-run it. %d assets, %s, %d flagged unused. "
            "Grep it: `grep -n \"steel\" docs/generated/asset-index.md`.*" % (len(assets), human(total), unused)]
    for kind, _ in KINDS:
        if kind in rows:
            text += ["", "## %s" % kind]
            for folder in sorted(rows[kind], key=str.lower):
                text += ["", "### %s" % folder] + rows[kind][folder]
    return "\n".join(text) + "\n", len(assets), unused


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, *kitconfig.get("KIT_GENERATED_DIR", "docs/generated").split("/"),
                                                  "asset-index.md"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text, count, unused = build(a.out)
    if a.check:
        old = ""
        if os.path.exists(a.out):
            with open(a.out, encoding="utf-8") as f:
                old = f.read()
        print("asset-index.md is up to date" if old == text else "asset-index.md is OUT OF DATE: run asset_index.py")
        return 0 if old == text else 1
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("%s: %d assets, %d flagged unused" % (rel(a.out), count, unused))
    return 0


if __name__ == "__main__":
    sys.exit(main())
