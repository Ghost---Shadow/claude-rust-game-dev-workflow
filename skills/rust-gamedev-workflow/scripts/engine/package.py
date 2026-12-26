#!/usr/bin/env python3
"""Release packaging (run it as tools/engine/package.sh).

    bash tools/engine/package.sh [--target TRIPLE ...] [--no-build] [--selftest]

For each target: builds the game's release binary, checks with objdump that a Windows exe imports only DLLs that Windows
itself ships (anything else would be a "DLL not found" box on the player's machine), zips it with a README naming the
version and commit, smoke-tests it (under Wine for a Windows exe on Linux, directly for a native one) when
KIT_PACKAGE_SMOKE_ARGS is set, and prints the size and SHA-256. Ends PACKAGE OK or PACKAGE FAILED: <why>.
A release build is a heavy job: bash tools/heavy.sh bash tools/engine/package.sh

Settings (environment, else kit.config.json):
  KIT_GAME_BIN            the binary's name (cargo --bin)                       required
  KIT_PACKAGE_TARGETS     target triples, ';' between them. Default: on Linux x86_64-pc-windows-gnu, else the machine's own
  KIT_DIST_DIR            where the zip goes                                     default dist
  KIT_PACKAGE_INCLUDE     files and folders (from the repo root) the game needs beside the exe, ';' between them
  KIT_PACKAGE_README      a text file to put first in the zip's README.txt
  KIT_PACKAGE_SMOKE_ARGS  arguments for a run that exits by itself, e.g. "--version" or "shot --view x --out s.png"
  KIT_PACKAGE_SMOKE_TIMEOUT_S  default 120
On Windows with the MSVC toolchain add `-C target-feature=+crt-static` (.cargo/config.toml), or the exe needs
vcruntime140.dll, which Windows does not ship. Needs: Python 3.9+, cargo, git; for windows-gnu on Linux the mingw-w64
linker and `rustup target add x86_64-pc-windows-gnu`.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

_d = os.path.dirname(os.path.abspath(__file__))
while _d and not os.path.isfile(os.path.join(_d, "kitconfig.py")) and _d != os.path.dirname(_d):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)
import kitconfig  # noqa: E402

# DLLs that are part of Windows 10 and later. Not here on purpose: vcruntime140, msvcp140, libgcc_s_seh-1, libstdc++-6,
# libwinpthread-1, vulkan-1 (installed by graphics drivers), xinput1_3 and d3dx* (the old DirectX redistributable).
SYSTEM_DLLS = set("""advapi32 avrt bcrypt bcryptprimitives cfgmgr32 combase comctl32 comdlg32 crypt32 d3d11 d3d12
d3dcompiler_47 dbghelp dcomp dnsapi dsound dwmapi dwrite d2d1 dxgi gdi32 gdiplus hid imm32 iphlpapi kernel32
kernelbase mfplat mmdevapi mpr msvcrt mswsock ncrypt netapi32 normaliz ntdll ole32 oleaut32 opengl32 powrprof propsys
psapi rpcrt4 secur32 setupapi shcore shell32 shlwapi ucrtbase user32 userenv uxtheme version winhttp wininet winmm
wintrust winspool ws2_32 wsock32 wtsapi32 xaudio2_9 xinput1_4 xinput9_1_0""".split())


class PackageError(Exception):
    pass


def is_system_dll(name):
    n = name.lower()
    stem = n[:-4] if n.endswith(".dll") else n[:-4] if n.endswith(".drv") else n
    return n.startswith(("api-ms-win-", "ext-ms-")) or n == "winspool.drv" or stem in SYSTEM_DLLS


def imports(exe):
    """The DLL names the exe imports, or None when no objdump on this machine can read it."""
    for tool in ("x86_64-w64-mingw32-objdump", "objdump", "llvm-objdump"):
        if not shutil.which(tool):
            continue
        r = subprocess.run([tool, "-p", exe], capture_output=True, text=True, errors="replace")
        names = re.findall(r"DLL Name:\s*(\S+)", r.stdout)
        if r.returncode == 0 and names:
            return sorted(set(names), key=str.lower)
    return None


def output(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip() if r.returncode == 0 else None


def build(root, binary, target, env):
    cmd = ["cargo", "build", "--release", "--bin", binary, "--target", target,
           "--message-format=json-render-diagnostics"]
    r = subprocess.run(cmd, cwd=root, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise PackageError("cargo build for %s failed (above)" % target)
    for line in r.stdout.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("reason") == "compiler-artifact" and m.get("executable") and m["target"]["name"] == binary:
            return m["executable"]
    raise PackageError("cargo built no binary named %s" % binary)


def version_of(root, binary):
    data = json.loads(output(["cargo", "metadata", "--format-version", "1", "--no-deps"], root) or "{}")
    for p in data.get("packages", []):
        if any(t["name"] == binary and "bin" in t["kind"] for t in p["targets"]):
            return p["version"]
    raise PackageError("no package of the workspace has a binary named %s" % binary)


def wine_env():
    """Our environment without TMPDIR: with it set, Wine 9 on Ubuntu 24.04 dies at the start, even for hello world
    ("free(): invalid pointer")."""
    env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
    env.setdefault("WINEDEBUG", "-all")
    return env


def smoke(exe, target, args, folder):
    """A line saying what the smoke run showed; raises when it failed."""
    if not args:
        return "smoke NOT CHECKED (KIT_PACKAGE_SMOKE_ARGS unset)"
    windows = "windows" in target
    env = dict(os.environ)
    if windows and os.name != "nt":
        wine = shutil.which("wine64") or shutil.which("wine")
        if not wine:
            return "smoke NOT CHECKED (no Wine)"
        try:  # a Wine that cannot start at all says nothing about the game
            probe = subprocess.run([wine, "cmd", "/c", "exit", "0"], capture_output=True, text=True, errors="replace",
                                   timeout=120, env=wine_env())
            broken = "" if probe.returncode == 0 else (probe.stderr.strip().splitlines() or ["exit %d" % probe.returncode])[-1]
        except (subprocess.TimeoutExpired, OSError) as e:
            broken = str(e)
        if broken:
            return "smoke NOT CHECKED (Wine does not start on this machine: %s)" % broken[:120]
        env = wine_env()
        cmd, how = [wine, exe] + args, "under Wine (not Windows: graphics, input and sound still need the real thing)"
    elif windows == (os.name == "nt"):
        cmd, how = [exe] + args, "on this machine"
    else:
        return "smoke NOT CHECKED (cannot run a %s binary here)" % target
    try:
        r = subprocess.run(cmd, cwd=folder, env=env, capture_output=True, text=True, errors="replace",
                           timeout=kitconfig.get_int("KIT_PACKAGE_SMOKE_TIMEOUT_S", 120))
    except subprocess.TimeoutExpired:
        raise PackageError("smoke run did not exit in time %s" % how)
    if r.returncode != 0:
        raise PackageError("smoke run exited %d %s:\n%s" % (r.returncode, how, (r.stderr or r.stdout)[-1500:]))
    return "smoke ok %s" % how


def add(zf, path, name):
    if os.path.isdir(path):
        for base, dirs, files in os.walk(path):
            dirs.sort()
            for f in sorted(files):
                full = os.path.join(base, f)
                zf.write(full, name + "/" + os.path.relpath(full, path).replace("\\", "/"))
    else:
        zf.write(path, name)


def package(repo, root, binary, target, env, built=None):
    exe = built or build(root, binary, target, env)
    lines = []
    if "windows" in target:
        names = imports(exe)
        if names is None:
            raise PackageError("cannot read the imports of %s: install an objdump (mingw-w64 or binutils)" % exe)
        foreign = [n for n in names if not is_system_dll(n)]
        if foreign:
            raise PackageError("the exe imports DLLs Windows does not ship: %s (link them statically, e.g. crt-static, "
                               "or a static C runtime for mingw)" % ", ".join(foreign))
        lines.append("imports only Windows DLLs: " + " ".join(names))
    else:
        lines.append("imports NOT CHECKED (not a Windows target)")
    version = version_of(root, binary) if built is None else "0.0.0"
    commit = (output(["git", "rev-parse", "--short=9", "HEAD"], repo) or "nogit")
    if output(["git", "status", "--porcelain"], repo):
        commit += "-dirty"
    name = "%s-%s-%s-%s" % (binary, version, commit, target)
    dist = os.path.join(repo, kitconfig.get("KIT_DIST_DIR", "dist"))
    os.makedirs(dist, exist_ok=True)
    zipped = os.path.join(dist, name + ".zip")
    include = kitconfig.get_list("KIT_PACKAGE_INCLUDE")
    missing = [i for i in include if not os.path.exists(os.path.join(repo, i))]
    if missing:
        raise PackageError("KIT_PACKAGE_INCLUDE names what is not there: " + ", ".join(missing))
    readme = ""
    given = kitconfig.get("KIT_PACKAGE_README")
    if given:
        with open(os.path.join(repo, given), encoding="utf-8") as f:
            readme = f.read().rstrip() + "\n\n"
    exe_name = os.path.basename(exe)
    readme += "%s %s\ncommit %s, built for %s\n\nUnzip the whole folder, then run %s.\n" % (
        binary, version, commit, target, exe_name)
    if "windows" in target:
        readme += "Windows may warn that the publisher is unknown (the exe is not signed): More info, Run anyway.\n"
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(exe, "%s/%s" % (name, exe_name))
            zf.writestr(name + "/README.txt", readme.replace("\n", "\r\n"))
            for i in include:
                add(zf, os.path.join(repo, i), "%s/%s" % (name, i.replace("\\", "/").rstrip("/")))
        # The smoke run uses what the player gets: the zip, unpacked.
        with zipfile.ZipFile(zipped) as zf:
            zf.extractall(tmp)
        unpacked = os.path.join(tmp, name, exe_name)
        os.chmod(unpacked, 0o755)
        try:
            lines.append(smoke(unpacked, target, kitconfig.get_cmd("KIT_PACKAGE_SMOKE_ARGS"), os.path.dirname(unpacked)))
        except PackageError:
            os.remove(zipped)  # a package that fails its smoke run is not left lying about to be sent
            raise
    with open(zipped, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    lines += ["%s  %.1f MB" % (zipped, os.path.getsize(zipped) / 1e6), "sha256 " + digest]
    return lines


def default_targets():
    if sys.platform.startswith("linux"):
        return ["x86_64-pc-windows-gnu"]
    host = re.search(r"^host:\s*(\S+)", output(["rustc", "-vV"], None) or "", re.M)
    return [host.group(1)] if host else []


def selftest():
    good = ["KERNEL32.dll", "api-ms-win-crt-math-l1-1-0.dll", "bcryptprimitives.dll", "WINSPOOL.DRV", "d3d12.dll"]
    bad = ["VCRUNTIME140.dll", "libgcc_s_seh-1.dll", "libwinpthread-1.dll", "vulkan-1.dll", "XINPUT1_3.dll", "SDL2.dll"]
    wrong = [n for n in good if not is_system_dll(n)] + [n for n in bad if is_system_dll(n)]
    print("selftest FAILED: %s" % wrong if wrong else "selftest ok: %d DLL names judged" % len(good + bad))
    return 1 if wrong else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", action="append", default=[])
    ap.add_argument("--no-build", metavar="EXE", help="package this already built binary")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    try:
        repo = kitconfig.repo_root()
        root = kitconfig.cargo_root(repo)
        binary = kitconfig.get("KIT_GAME_BIN")
        if not binary:
            raise PackageError("set KIT_GAME_BIN to the game's binary name")
        if not root:
            raise PackageError("no Cargo.toml found (set KIT_CARGO_ROOT)")
        targets = a.target or kitconfig.get_list("KIT_PACKAGE_TARGETS") or default_targets()
        if not targets:
            raise PackageError("no target (set KIT_PACKAGE_TARGETS)")
        for target in targets:
            installed = output(["rustup", "target", "list", "--installed"], None) if shutil.which("rustup") else None
            if installed is not None and target not in installed.split():
                raise PackageError("target %s is not installed (rustup target add %s)" % (target, target))
            for line in package(repo, root, binary, target, kitconfig.target_dir(), a.no_build):
                print(line)
    except PackageError as e:
        print("PACKAGE FAILED: %s" % e)
        return 1
    print("PACKAGE OK: %s" % ", ".join(targets))
    return 0


if __name__ == "__main__":
    sys.exit(main())
