#!/usr/bin/env python3
"""One place for every setting the kit's scripts read (no machine paths, no project names live in the scripts).

Lookup order for a key such as KIT_SHOT_CMD:
  1. the environment variable of that name,
  2. a JSON file `kit.config.json` (key = the same name, any case), found from $KIT_CONFIG, else by walking up from the
     current directory, else from this file's directory,
  3. the default the caller passes (often None: the script then says what to set).

    python tools/kitconfig.py get KIT_SHOT_CMD [default]  print one value (empty line when unset), for shell scripts
    python tools/kitconfig.py show                        every key found in the environment and the config file

A list may be written as a JSON list or as one string with ';' between the entries. A command may be a JSON list of
arguments or one string, split the way a shell splits it (on Windows write paths with forward slashes).

From Python:  import kitconfig;  kitconfig.get("KIT_WORKERS", "2");  kitconfig.get_int("KIT_HEAVY_MIN_FREE_MB", 1500)
A script that lives in a sub-folder walks up to find this module (the few lines in its header).
"""
import json
import os
import shlex
import shutil
import sys

_CACHE = {}

# Folders no index, audit or lint walks into (bazel-* is matched by prefix, see skip_dir).
SKIP_DIRS = {".git", ".claude", "target", "node_modules", "worktrees", "build", "dist", "__pycache__", "third_party", "vendor"}


def _find_file():
    explicit = os.environ.get("KIT_CONFIG")
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    for start in (os.getcwd(), os.path.dirname(os.path.abspath(__file__))):
        d = os.path.abspath(start)
        while True:
            p = os.path.join(d, "kit.config.json")
            if os.path.isfile(p):
                return p
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
    return None


def _file_values():
    if "file" not in _CACHE:
        values = {}
        path = _find_file()
        if path:
            try:
                with open(path, encoding="utf-8-sig") as f:
                    raw = json.load(f)
                values = {str(k).upper(): v for k, v in raw.items() if not str(k).startswith("_")}
            except (OSError, ValueError, AttributeError) as e:
                print("kitconfig: cannot read %s: %s" % (path, e), file=sys.stderr)
        _CACHE["file"] = values
        _CACHE["path"] = path
    return _CACHE["file"]


def raw(key):
    """The value of `key` as it was written (env string, or the JSON value), else None."""
    v = os.environ.get(key)
    if v not in (None, ""):
        return v
    v = _file_values().get(key.upper())
    return None if v in (None, "", []) else v


def get(key, default=None):
    """The value of `key` (env first, then kit.config.json), else `default`. Always a string or the default."""
    v = raw(key)
    if v is None:
        return default
    if isinstance(v, list):
        return ";".join(str(x) for x in v)
    if isinstance(v, bool):
        return "1" if v else "0"
    return str(v)


def get_int(key, default):
    try:
        return int(get(key, default))
    except (TypeError, ValueError):
        return int(default)


def get_float(key, default):
    try:
        return float(get(key, default))
    except (TypeError, ValueError):
        return float(default)


def get_flag(key, default=False):
    v = get(key)
    return default if v is None else v.strip().lower() not in ("0", "no", "off", "false", "none")


def get_list(key, default=None, sep=";"):
    """A list setting: a JSON list, or a `sep`-separated string (the default's entries when unset)."""
    v = raw(key)
    if isinstance(v, list):
        return [str(p).strip() for p in v if str(p).strip()]
    s = str(v) if v is not None else default
    return [p.strip() for p in s.split(sep) if p.strip()] if s else []


def get_cmd(key, default=None):
    """A command setting as a list of arguments ([] when unset)."""
    v = raw(key)
    if v is None:
        v = default
    if not v:
        return []
    if isinstance(v, list):
        return [str(a) for a in v]
    if os.name == "nt":
        return [a[1:-1] if len(a) > 1 and a[0] == a[-1] and a[0] in "\"'" else a for a in shlex.split(v, posix=False)]
    return shlex.split(v)


_DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def work_days(default="monday"):
    """The user's working days as weekday numbers (Monday = 0), from KIT_WORK_DAY: one or more day names ("tuesday", "tue,wed")
    or numbers (0-6, Monday = 0), comma-separated. "none" or "off" is no day. Unreadable values fall back to the default. The week-start
    checklist is shown on the first of these days, and the burn-down counts only these days as working days (others are overtime)."""
    value = get("KIT_WORK_DAY", default) or default
    if value.strip().lower() in ("none", "off", "no"):
        return ()
    days = []
    for part in value.replace(";", ",").split(","):
        part = part.strip().lower()
        if not part:
            continue
        if part.isdigit() and 0 <= int(part) <= 6:
            days.append(int(part))
        elif part[:3] in _DAYS:
            days.append(_DAYS[part[:3]])
    if not days:  # unreadable: the default's own days
        days = [_DAYS[d.strip().lower()[:3]] for d in default.split(",") if d.strip().lower()[:3] in _DAYS]
    return tuple(sorted(set(days)))


def config_path():
    _file_values()
    return _CACHE.get("path")


def repo_root(start=None):
    """The nearest folder at or above `start` that holds .git (a worktree's .git is a file) or kit.config.json."""
    d = os.path.abspath(start or os.getcwd())
    first = d
    while True:
        if os.path.exists(os.path.join(d, ".git")) or os.path.isfile(os.path.join(d, "kit.config.json")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return first
        d = parent


def cargo_root(root=None):
    """KIT_CARGO_ROOT (relative ones from the repo root), else the repo root if it holds Cargo.toml, else the first folder
    under it that does. None when there is none."""
    root = os.path.abspath(root or repo_root())
    explicit = get("KIT_CARGO_ROOT")
    if explicit:
        return os.path.normpath(os.path.join(root, explicit))
    if os.path.isfile(os.path.join(root, "Cargo.toml")):
        return root
    try:
        for name in sorted(os.listdir(root)):
            if not skip_dir(name) and os.path.isfile(os.path.join(root, name, "Cargo.toml")):
                return os.path.join(root, name)
    except OSError:
        pass
    return None


def code_roots(root=None):
    """KIT_CODE_ROOTS (relative ones from the repo root), else crates/, else src/, else the repo root."""
    root = os.path.abspath(root or repo_root())
    given = get_list("KIT_CODE_ROOTS")
    if given:
        return [os.path.normpath(os.path.join(root, g)) for g in given]
    found = [os.path.join(root, n) for n in ("crates", "src") if os.path.isdir(os.path.join(root, n))]
    return found or [root]


def skip_dir(name):
    return name in SKIP_DIRS or name.startswith("bazel-")


def walk(top, suffixes):
    """Every file under `top` ending in one of `suffixes`, skipping target, .git, worktrees, bazel-*, build and the like."""
    if os.path.isfile(top):
        if top.endswith(tuple(suffixes)):
            yield top
        return
    for base, dirs, files in os.walk(top):
        dirs[:] = sorted(d for d in dirs if not skip_dir(d))
        for f in sorted(files):
            if f.endswith(tuple(suffixes)):
                yield os.path.join(base, f)


def target_dir(env=None):
    """A copy of the environment with CARGO_TARGET_DIR set from KIT_CARGO_TARGET_DIR when the caller has set none."""
    env = dict(os.environ if env is None else env)
    shared = get("KIT_CARGO_TARGET_DIR")
    if shared and not env.get("CARGO_TARGET_DIR"):
        env["CARGO_TARGET_DIR"] = shared
    return env


def models_dir(start=None):
    """KIT_MODELS_DIR (from the repo root), else <repo>/assets: where the Blender tools look for models."""
    root = repo_root(start)
    return os.path.normpath(os.path.join(root, get("KIT_MODELS_DIR", "assets")))


def blender_exe():
    """KIT_BLENDER_EXE, else `blender` on PATH, else Blender's usual Windows install path (a launcher then fails loudly if absent)."""
    return (get("KIT_BLENDER_EXE") or shutil.which("blender")
            or (r"C:\Program Files\Blender Foundation\Blender\blender.exe" if os.name == "nt" else "blender"))


def main(argv):
    if len(argv) >= 3 and argv[1] == "get":
        v = get(argv[2], argv[3] if len(argv) > 3 else "")
        print(v if v is not None else "")
        return 0
    if len(argv) >= 2 and argv[1] == "show":
        print("config file: %s" % (config_path() or "(none)"))
        for k, v in sorted(_file_values().items()):
            print("  file  %s = %s" % (k, v))
        for k, v in sorted(os.environ.items()):
            if k.startswith("KIT_") or k == "CARGO_TARGET_DIR":
                print("  env   %s = %s" % (k, v))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
