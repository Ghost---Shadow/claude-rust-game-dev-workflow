---
name: rust-gamedev-workflow
description: Set up and run a Rust game project with an in-house or code-first engine (wgpu or your own renderer) with Claude Code the way a long-running solo project did. Covers checking every claim by running it headless (fast gate, per-test time limits, replay determinism, screenshots, performance baseline, release packaging for Windows), a Haiku "runner", builder agents in worktrees with briefs, hooks that show a yes/no checklist at each moment (spawn, agent start and wrap-up, merge, commit, week start), heavy-job locking for RAM-limited machines, a todo/playtest/forecast loop with a burn-down, human-review before/after pairs, a picture-review tier, coordinator notes kept in the repo and a CLAUDE.md template. Use when starting or onboarding a Rust or custom-engine game in Claude Code, when asked to set up screenshot, replay or test tooling, agents, playtest or human-review workflow, or when a session keeps re-asking permission, crashing the machine with parallel heavy jobs, or "fixing" visual bugs without looking at a picture.
when_to_use: Rust game, custom engine, in-house engine, wgpu, code-first game, game dev workflow, headless screenshots, shot tool, replay determinism, deterministic simulation, golden pictures, performance baseline, package a Windows build, picture review, human review pairs, builder brief, worktrees for agents, playtest forecast, checklists and hooks, burn-down, CLAUDE.md for a game project, coordinator notes.
---

# Rust game-dev workflow for Claude Code

A process kit ported from a Unity one that grew in a real project, for games whose engine is code. It is **process and tooling only**: how Claude works with headless tools, tests, agents, git, reviews and machine limits. It deliberately holds no art direction, design taste or tone: those are the user's, and `references/art-and-taste.template.md` is where they go.

Paths below are relative to this skill: `${CLAUDE_SKILL_DIR}`. The scripts run on Linux (including cloud sessions) and on Windows with Git Bash. Treat them as a starting point and adapt.

## When to use this skill

- The user is starting a Rust game, or one on their own engine, in Claude Code and wants the workflow set up once.
- The user wants Claude to check its work by running it: builds, tests, replays, screenshots.
- The user runs several agents or sessions and needs rules for briefs, worktrees, merges, send-backs and wrap-up.
- The machine pages to disk or crashes under parallel builds, bakes or test runs.
- Visual fixes keep "coming back" because nothing looked at a picture.

Do not use it for questions about a library's API (read its source or docs) or for art and design decisions.

## The rule behind everything

**The game is code and runs headless, so every claim is checked by running it: a build, a test, a replay or a picture.** ONE heavy job (release build, full test run, bake) runs at a time. Decide and go. A fix is not fixed until a picture or a test shows it.

## Setup order

Do these in order; each takes minutes.

1. **Machine facts, asked once.** Ask the user, in one short message with defaults stated: RAM to spare, whether the machine has an integrated GPU next to a discrete one, which operating system they play on, which day(s) of the week they work (`KIT_WORK_DAY`) and how to read ETAs, whether a DCC (Blender) session exists (it then gets no agents), languages and banned words for shipped text. Read `references/machine-and-safety.md`. Keep repo paths short.
2. **Install the tooling.**
   `python ${CLAUDE_SKILL_DIR}/scripts/install.py <repo-root> --samples --seeds --hooks` (`--dry-run` first to see what it would do).
   It copies `scripts/` to `<repo>/tools/`, the sample docs into `docs/`, the todo and agent files, writes the coordinator seeds as one note each into `<repo>/docs/process/coordinator/` with a `README.md` index, merges the hooks into `.claude/settings.json` and writes a starter `kit.config.json`. It never overwrites a file. **The seeds are process documents in the repo, not private Claude memory.** Skip or delete seeds marked (conditional) until their condition is true; confirm the (ask once) ones.
3. **Configure in one place:** `<repo>/kit.config.json` (environment variables of the same name win). The installer fills what it can read from the cargo workspace; check `KIT_GAME_BIN`, `KIT_SIM_CRATES`, and the three commands below. `python tools/kitconfig.py show` prints what is set. The full table is in the README.
4. **The fast gate:** `bash tools/engine/check.sh` must end `CHECK OK`. Add targets to `KIT_CHECK_TARGETS` (the player's OS, the web). `python tools/engine/tests.py --list` shows what a diff would test.
5. **The engine's commands:** give the game binary `shot`, `replay` and `bench` subcommands to the contracts in `references/engine-workflow.md` section 1, set `KIT_SHOT_CMD`, `KIT_REPLAY_CMD`, `KIT_BENCH_CMD`, then take a first picture and read it, record a first replay and `--bless` it, and `perf.py --update` on the target machine.
6. **CLAUDE.md.** Copy `references/CLAUDE.md.template` to the repo root as `CLAUDE.md`, fill the `{{...}}` slots, delete what does not apply. Keep it short.
7. **Art and taste.** Fill `docs/art-and-taste.md` with the user, or from their words. Add a line whenever the user corrects taste.
8. **Hooks and agents.** Check the merged hooks: the checklist hooks (SessionStart, Agent spawn, SubagentStart, Bash, UserPromptSubmit, PostToolUse), the SubagentStop wrap-up and the idle chime, all run through `tools/hooks/py.sh` (`python3` or `python`; every failure swallowed). The two Haiku agents are `.claude/agents/runner.md` and `picture-reviewer.md`; `.claude/workflows/lane.js` is a builder, a reviewer and a mend for one box (for users who opted into workflows). The chime needs `ffplay` and your own `tools/done-chime.ogg`; without them, or in a cloud session, it stays silent.
9. **Docs.** Adapt `docs/agents/builder-brief.md`, `docs/agents/common-knowledge-and-mistakes.md` (its first section is the rules every agent follows), `docs/process/*` with **`docs/process/checklists/`**, `docs/human-review/`, `docs/ledgers/`, `docs/playtest-forecast.md` and the todo files to the project.
10. **Git guard hooks** (`references/engine-workflow.md` section 10); not versioned, so re-add after a fresh clone.
11. **The player's build:** `bash tools/heavy.sh bash tools/engine/package.sh` once, early, so that "it runs on their machine" is true from the start.
12. **The in-game report key (F9)**, built before the first playtest: one key takes the picture, then a one-line note, and files both with the camera line, the save and the input tail (`references/agents-and-workflow.md` section 8).

## Daily rules in short

- **Checks:** `check.sh` before every commit; `tests.py` for what changed; `replay.py` for the simulation; `shot.py` for anything visible; `perf.py` for speed. A skipped check is NOT CHECKED, never passed.
- **Heavy jobs:** `bash tools/heavy.sh <cmd>` waits for free RAM, then the lock. One at a time. Timeouts on every command. Never `&` a batch script in a foreground call.
- **Agents:** at most two builders at once. The first try mid-tier (Sonnet); sent back once, mid-tier again; sent back twice, the top model at high effort with every earlier attempt in the brief; the fast model for mechanical and play work; pass `model` on every Agent call; no model version numbers in rules. The brief opens with the ticket in the user's own words and adds only what is particular. A wrong result is re-queued, never just noted.
- **Worktrees:** one per agent; `python tools/process/worktrees.py --clean --keep <ids>` after every merge.
- **Git:** commit on `main` (or the session's given branch, `KIT_MAIN_BRANCH`) when done and checked, always push, stage exact paths (never `-a`, `-A`, `.`), never LFS, only reusable scripts in `tools/`.
- **Pictures:** read each one full size, one at a time; every merged task gets a before/after pair in `docs/human-review/<date>.md`; a pair that shows the fix did not take goes back to its author.
- **Tests:** plain logic first; replays and bots for behaviour; the smallest world; full runs on request; a fix for something asked before gets a test that fails if it comes back.
- **Todo:** `todo.md` holds only what is next; no feature the user did not name goes in, not even as "Decide".
- **Checklists:** go down `docs/process/checklists/` at each moment (the hooks show most). New standing rules go into the process, never private memory.
- **Estimates:** as a fraction of the 5-hour usage limit, never in days.

## References (read the one you need)

| File | Read it when |
|---|---|
| `references/engine-workflow.md` | the engine's commands, building and disk, headless GPU, hot reload, picture traps, the testing pyramid, packaging, git guards |
| `references/agents-and-workflow.md` | sessions, models and escalation, briefs, worktrees, checklists and their hooks, merging, todo layout, playtest ritual, human review, picture-review tier |
| `references/machine-and-safety.md` | RAM, SSD, GPU, long paths, heavy jobs, timeouts, privacy, money, secrets, git |
| `references/coordinator-seeds.md` | ready notes for `docs/process/coordinator/` with Why and How to apply, plus the index |
| `references/CLAUDE.md.template` | the short project CLAUDE.md |
| `references/art-and-taste.template.md` | the user's own look, taste and tone (empty slots) |
| `references/samples/` | sample docs: agents, process and checklists, human review, ledgers, forecast, todo files, Claude agents and hooks |
| `scripts/README.md` | every script, how to run it and what it reads |

## Principles in one breath

Run it or it isn't so. Decide and go; ask only for what is the user's alone. Mid-tier model first, top model on failure, fast model for mechanical work. A wrong result is re-queued until right, and a fix is verified by a picture or a test. One heavy job at a time. Build only the delta. Estimates are percentages of the usage limit. Rules live in the process, never in private memory. Taste is the user's: keep it in `docs/art-and-taste.md`, not in the rules.
