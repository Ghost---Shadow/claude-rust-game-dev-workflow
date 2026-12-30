"""The kit's own tests: install it into a copy of tests/fixture (a tiny cargo workspace) and run what it installed.

    python -m unittest discover -s tests -v

Needs: git, Python 3.8+. The tests that build the fixture need cargo, the ones that run shell scripts need bash, the ones
that take pictures need Pillow; each says so when it is skipped. KIT_TEST_TARGET_DIR keeps the fixture's build between runs.
"""
import glob
import importlib.util
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(REPO, "skills", "rust-gamedev-workflow")
SCRIPTS = os.path.join(SKILL, "scripts")
FIXTURE = os.path.join(REPO, "tests", "fixture")


def find_bash():
    """Git's bash on Windows: the `bash` on PATH there is often the WSL stub."""
    if os.name == "nt":
        git = shutil.which("git")
        if git:
            root = os.path.dirname(os.path.dirname(git))
            for p in (os.path.join(root, "bin", "bash.exe"), os.path.join(os.path.dirname(root), "bin", "bash.exe")):
                if os.path.isfile(p):
                    return p
    return shutil.which("bash")


BASH = find_bash()
CARGO = shutil.which("cargo")
PILLOW = importlib.util.find_spec("PIL") is not None


def run(cmd, cwd, stdin="", env=None, timeout=600):
    e = {k: v for k, v in os.environ.items() if not k.startswith("KIT_") and k not in ("CLAUDE_PROJECT_DIR", "CARGO_TARGET_DIR")}
    e.update(env or {})
    return subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=e, timeout=timeout)


def py(script, *args, **kw):
    return run([sys.executable, script] + list(args), **kw)


def git(cwd, *args):
    r = run(["git", "-c", "user.name=kit", "-c", "user.email=kit@example.invalid", "-c", "commit.gpgsign=false"] + list(args), cwd)
    assert r.returncode == 0, (args, r.stdout, r.stderr)
    return r.stdout


def snapshot(folder):
    out = {}
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in (".git", "target", "__pycache__")]
        for f in files:
            with open(os.path.join(base, f), "rb") as fh:
                out[os.path.relpath(os.path.join(base, f), folder)] = fh.read()
    return out


def new_project(parent, name="game"):
    root = os.path.join(parent, name)
    shutil.copytree(FIXTURE, root, ignore=shutil.ignore_patterns("target", "__pycache__"))
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "kit")
    git(root, "config", "user.email", "kit@example.invalid")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")
    return root


def install(root, *args):
    return py(os.path.join(SCRIPTS, "install.py"), root, *args, cwd=REPO)


class Sources(unittest.TestCase):
    def test_every_python_file_compiles(self):
        files = glob.glob(os.path.join(SCRIPTS, "**", "*.py"), recursive=True)
        self.assertGreater(len(files), 20)
        with tempfile.TemporaryDirectory() as tmp:
            for n, f in enumerate(files):
                py_compile.compile(f, cfile=os.path.join(tmp, "%d.pyc" % n), doraise=True)

    @unittest.skipUnless(BASH, "no bash")
    def test_every_shell_script_parses(self):
        for f in glob.glob(os.path.join(SCRIPTS, "**", "*.sh"), recursive=True):
            r = run([BASH, "-n", f.replace("\\", "/")], REPO)
            self.assertEqual(r.returncode, 0, f + r.stderr)

    def test_manifests(self):
        def load(*p):
            with open(os.path.join(REPO, *p), encoding="utf-8") as f:
                return json.load(f)
        plugin = load(".claude-plugin", "plugin.json")
        market = load(".claude-plugin", "marketplace.json")
        self.assertEqual(plugin["name"], "rust-gamedev-workflow")
        self.assertEqual(market["plugins"][0]["name"], plugin["name"])
        self.assertEqual(market["plugins"][0]["version"], plugin["version"])
        load("skills", "rust-gamedev-workflow", "references", "samples", "claude", "settings.hooks.json")
        with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("---\nname: rust-gamedev-workflow\n"))

    def test_selftests(self):
        for script in ("engine/sim_lint.py", "engine/package.py"):
            r = py(os.path.join(SCRIPTS, script), "--selftest", cwd=REPO)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Install(unittest.TestCase):
    def test_dry_run_changes_nothing_then_installs_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = new_project(tmp)
            os.makedirs(os.path.join(root, ".claude"))
            mine = {"permissions": {"allow": ["Bash(ls:*)"]},
                    "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}
            with open(os.path.join(root, ".claude", "settings.json"), "w", encoding="utf-8") as f:
                json.dump(mine, f)
            with open(os.path.join(root, "todo.md"), "w", encoding="utf-8") as f:
                f.write("my own list\n")
            before = snapshot(root)
            r = install(root, "--samples", "--seeds", "--hooks", "--dry-run")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(snapshot(root), before)

            r = install(root, "--samples", "--seeds", "--hooks")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            after = snapshot(root)
            for path, content in before.items():
                if not path.endswith(("settings.json", ".gitignore", ".gitattributes")):
                    self.assertEqual(after[path], content, path)
            with open(os.path.join(root, ".claude", "settings.json"), encoding="utf-8") as f:
                settings = json.load(f)
            self.assertEqual(settings["permissions"], mine["permissions"])
            self.assertIn("echo mine", json.dumps(settings["hooks"]["Stop"]))
            self.assertIn("checklists.py session", json.dumps(settings["hooks"]["SessionStart"]))
            for p in ("tools/engine/shot.py", "tools/hooks/py.sh", ".claude/agents/runner.md", "docs/agents/reviewer-brief.md",
                      "docs/process/checklists/build-and-run.md", "docs/process/coordinator/README.md",
                      "docs/process/coordinator/the-game-is-headless.md", "CLAUDE.md.template"):
                self.assertTrue(os.path.isfile(os.path.join(root, p)), p)
            with open(os.path.join(root, "docs", "process", "coordinator", "README.md"), encoding="utf-8") as f:
                index = f.read()
            for line in index.splitlines():
                if line.startswith("- [") and "](../" not in line:
                    name = line.split("](", 1)[1].split(")", 1)[0]
                    self.assertTrue(os.path.isfile(os.path.join(root, "docs", "process", "coordinator", name)), name)

            r = install(root, "--samples", "--seeds", "--hooks")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(snapshot(root), after)


class Installed(unittest.TestCase):
    """One installed project shared by the tests of the tools."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kit-test-")
        cls.root = new_project(cls.tmp)
        r = install(cls.root, "--samples", "--seeds", "--hooks")
        assert r.returncode == 0, r.stdout + r.stderr
        git(cls.root, "add", "-A")
        git(cls.root, "commit", "-q", "-m", "install the kit")
        cls.env = {"CLAUDE_PROJECT_DIR": cls.root, "KIT_HEAVY_LOCK": os.path.join(cls.tmp, "heavy.lock").replace("\\", "/"),
                   "KIT_HEAVY_MIN_FREE_MB": "0", "KIT_TEST_OUT": os.path.join(cls.tmp, "results"),
                   "CARGO_TARGET_DIR": os.environ.get("KIT_TEST_TARGET_DIR") or os.path.join(cls.tmp, "target")}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def tool(self, *args, **kw):
        kw.setdefault("env", self.env)
        script = os.path.join(self.root, "tools", *args[0].split("/"))
        if script.endswith(".sh"):
            return run([BASH, script.replace("\\", "/")] + list(args[1:]), self.root, **kw)
        return py(script, *args[1:], cwd=self.root, **kw)

    def ok(self, r, *words):
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        for w in words:
            self.assertIn(w, out)
        return out

    def context(self, mode, payload):
        r = self.tool("hooks/checklists.py", mode, stdin=json.dumps(payload))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def test_hooks(self):
        self.assertIn("The game is headless", self.context("session", {"session_id": "s1"}))
        agent = {"subagent_type": "general-purpose", "description": "world: build the shelf"}
        self.assertIn("Checklist", self.context("spawn", {"session_id": "s1", "tool_input": agent}))
        start = self.context("agent-start", {"session_id": "s1", "agent_type": "general-purpose"})
        self.assertIn("docs/agents/world/knowledge.md", start)
        self.assertIn("Rules for every agent", start)
        self.assertIn("Build and run work", start)
        self.assertEqual(self.context("agent-start", {"session_id": "s1", "agent_type": "runner"}), "")
        bash = {"session_id": "s2", "tool_input": {"command": "git commit -m x"}}
        self.assertIn("Commit", self.context("bash", bash))
        self.assertEqual(self.context("bash", bash), "", "at most once every 30 minutes")
        shot = {"session_id": "s3", "tool_input": {"command": "python tools/engine/shot.py --view a"}}
        self.assertIn("Before screenshot", self.context("bash", shot))
        self.assertTrue(self.context("prompt", {"prompt": "the door is still broken"}))
        self.assertEqual(self.context("prompt", {"prompt": "add a door"}), "")

        stop = {"session_id": "s1", "agent_id": "a1", "agent_type": "general-purpose"}
        first = self.tool("hooks/agent_exit_checklist.py", stdin=json.dumps(stop))
        self.assertEqual(json.loads(first.stdout)["decision"], "block")
        second = self.tool("hooks/agent_exit_checklist.py", stdin=json.dumps(dict(stop, stop_hook_active=True)))
        self.assertEqual((second.returncode, second.stdout.strip()), (0, ""))
        self.assertIn("Cleanup after an agent", self.context("cleanup", {"session_id": "s1"}))

    def test_a_reviewer_leaves_without_the_builders_list(self):
        path = os.path.join(self.root, "agent-r1.jsonl")
        for brief, held in (("builder-brief.md", True), ("reviewer-brief.md", False)):
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps({"message": "Read docs/agents/%s" % brief}) + "\n" + json.dumps({"message": "reviewer-brief.md"}))
            stop = {"session_id": "s9", "agent_id": "r1", "agent_type": "claude", "agent_transcript_path": path}
            r = self.tool("hooks/agent_exit_checklist.py", stdin=json.dumps(stop))
            self.assertEqual("block" in r.stdout, held, brief)

    def test_an_agents_prompt_is_three_lines(self):
        spawn = lambda lines: self.tool("hooks/checklists.py", "spawn", stdin=json.dumps({"session_id": "s8", "tool_input": {
            "subagent_type": "claude", "description": "core: a task", "prompt": "\n".join(["Read this"] * lines)}})).stdout
        self.assertIn('"deny"', spawn(4))
        self.assertNotIn('"deny"', spawn(3))

    def test_hooks_swallow_every_failure(self):
        for mode in ("session", "spawn", "agent-start", "bash", "prompt", "cleanup", "no-such-mode"):
            r = self.tool("hooks/checklists.py", mode, stdin="not json {")
            self.assertEqual(r.returncode, 0, mode + r.stderr)
        r = self.tool("hooks/agent_exit_checklist.py", stdin="not json {")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        r = self.tool("hooks/chime_when_idle.py", stdin="{}", env=dict(self.env, CLAUDE_CODE_REMOTE="true"))
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(BASH, "no bash")
    def test_hook_commands_as_settings_json_runs_them(self):
        with open(os.path.join(self.root, ".claude", "settings.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        payload = json.dumps({"session_id": "cmd", "tool_input": {"command": "git merge topic"}, "prompt": "it crashes"})
        env = dict(self.env, CLAUDE_PROJECT_DIR=self.root.replace("\\", "/"), CLAUDE_CODE_REMOTE="true")
        count = 0
        for event, entries in hooks.items():
            for entry in entries:
                for h in entry["hooks"]:
                    r = run([BASH, "-c", h["command"]], self.root, stdin=payload, env=env)
                    self.assertEqual(r.returncode, 0, event + h["command"] + r.stderr)
                    count += 1
        self.assertGreaterEqual(count, 9)
        r = self.tool("hooks/py.sh", "no_such_hook.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(BASH, "no bash")
    def test_heavy_lock(self):
        self.ok(self.tool("heavy.sh", "echo", "under-the-lock"), "under-the-lock")
        self.ok(self.tool("heavy.sh", "--status"))

    def test_indexes_and_audits(self):
        for args in (("index/code_index.py",), ("index/generate-onboarding.py",), ("index/asset_index.py",),
                     ("audit/dupes.py",), ("audit/near_dupes.py",), ("audit/find_strings.py",),
                     ("search/asset_search.py", "sim")):
            self.ok(self.tool(*args))
        self.ok(self.tool("index/generate-onboarding.py", "--check"))
        self.ok(self.tool("index/derelict_scan.py", "--out", os.path.join(self.tmp, "derelict.json")))

    def test_progress_and_process(self):
        self.ok(self.tool("progress/burndown.py", "--print"))
        self.ok(self.tool("process/move_done.py"))
        r = self.tool("process/worktrees.py", env=dict(self.env, KIT_MIN_FREE_GB="0"))
        self.ok(r)

    @unittest.skipUnless(BASH, "no bash")
    def test_commit_on_main(self):
        bare = os.path.join(self.tmp, "remote.git")
        git(self.tmp, "init", "-q", "--bare", bare)
        git(self.root, "remote", "add", "origin", bare)
        with open(os.path.join(self.root, "note.txt"), "w", encoding="utf-8") as f:
            f.write("x\n")
        self.ok(self.tool("process/commit_on_main.sh", "a note", "note.txt"), "a note")
        self.assertIn("a note", git(bare, "log", "--oneline", "main"))
        r = self.tool("process/commit_on_main.sh", "no", "note.txt", env=dict(self.env, KIT_MAIN_BRANCH="other"))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)

    @unittest.skipUnless(BASH and CARGO, "no bash or cargo")
    def test_check_and_tests(self):
        self.ok(self.tool("engine/check.sh"), "CHECK OK")
        self.ok(self.tool("engine/tests.py", "--all"), "TESTS OK", "NOT CHECKED")
        self.ok(self.tool("engine/test_times_html.py", "--out", os.path.join(self.tmp, "times.html")))

    @unittest.skipUnless(CARGO, "no cargo")
    def test_replay_and_perf(self):
        self.ok(self.tool("engine/replay.py", "--bless", "tests/replays/basic.replay"))
        self.ok(self.tool("engine/replay.py"))
        self.assertEqual(self.tool("engine/perf.py").returncode, 3, "no baseline is not a pass")
        self.ok(self.tool("engine/perf.py", "--update"))
        self.ok(self.tool("engine/perf.py", env=dict(self.env, KIT_PERF_TOLERANCE_PCT="100000")))

    @unittest.skipUnless(CARGO and PILLOW, "no cargo or Pillow")
    def test_shots(self):
        out = os.path.join(self.tmp, "shot.png")
        self.ok(self.tool("engine/shot.py", "--camera", "-2,1.7,-3,45,10", "--out", out), "SHOT")
        self.assertTrue(os.path.isfile(out))
        r = self.tool("engine/shot.py", "--view", "wall", "--out", os.path.join(self.tmp, "wall.png"))
        self.assertNotEqual(r.returncode, 0, "a blank picture is refused")


if __name__ == "__main__":
    unittest.main()
