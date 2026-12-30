# rust-gamedev-workflow

A Claude Code skill (installable as a plugin) for setting up and running a **Rust game with an in-house, code-first engine** with Claude: every claim checked by running it headless (fast gate, tests, replays, screenshots, performance, packaging), builder agents with briefs, yes/no checklists shown by hooks at each moment, heavy-job locking for RAM-limited machines, a todo / playtest / forecast loop, human-review before/after pairs and a picture-review tier.

It is **process and tooling only**. Art direction, look, set dressing, UI palette, tone and what players asked for are the user's own: they go in `docs/art-and-taste.md`, started from an empty template.

It is a port of [claude-unity-gamedev-workflow](https://github.com/Ghost---Shadow/claude-unity-gamedev-workflow), which grew in a real, long-running project; the working rules are its.

## Status

Version 0.1.0. The Python and shell tools are tested on a small cargo fixture (`tests/`), on Linux and Windows in CI. They have **not** yet been through a long project of their own. The Blender scripts were carried over and were not run for this port. Nothing here is an official Anthropic product.

## Install

As a plugin, inside Claude Code:

```
/plugin marketplace add Ghost---Shadow/claude-rust-game-dev-workflow
/plugin install rust-gamedev-workflow@rust-gamedev-workflow
```

Or clone the repo and copy `skills/rust-gamedev-workflow` into `~/.claude/skills/` (or a project's `.claude/skills/`).

Then ask Claude, for example: "set up the Rust game workflow for this repo". `SKILL.md` gives the setup order.

## Quick start

```
python <skill>/scripts/install.py <repo-root> --samples --seeds --hooks --dry-run
python <skill>/scripts/install.py <repo-root> --samples --seeds --hooks
cd <repo-root> && bash tools/engine/check.sh
```

The installer never overwrites a file. It copies `scripts/` to `tools/`, the sample docs, todo files and agents, writes the coordinator seeds into `docs/process/coordinator/`, merges the hooks into `.claude/settings.json` (keeping what is there), writes a starter `kit.config.json` and adds ignore lines.

Then give your game binary `shot`, `replay` and `bench` subcommands (contracts in `references/engine-workflow.md`) and set `KIT_SHOT_CMD`, `KIT_REPLAY_CMD` and `KIT_BENCH_CMD`.

Needs: Python 3.8+, git, cargo with clippy; Git Bash on Windows. Pillow for `shot.py`'s blank check and pairs; matplotlib for the burn-down charts; `ffplay` for the chime; mingw-w64 and the `x86_64-pc-windows-gnu` target to build a Windows exe on Linux.

## What is inside

```
.claude-plugin/              plugin.json, marketplace.json
skills/rust-gamedev-workflow/
  SKILL.md                   when to use it, setup order, daily rules
  references/                engine workflow, agents and workflow, machine and safety, coordinator seeds,
                             CLAUDE.md and art-and-taste templates, sample docs, agents and hooks
  scripts/                   mirrors a project's tools/ folder (scripts/README.md lists each)
tests/                       unittest suite and a tiny cargo workspace it runs against
```

## Settings

Every setting is read as: environment variable, then `kit.config.json` (key = the same name), then the default. `python tools/kitconfig.py show` prints what is set. Lists are JSON lists or `;`-separated strings.

### Project, build and checks

| Key | Default | Meaning |
|---|---|---|
| `KIT_PROJECT_NAME` | the repo folder's name | name used by the indexes |
| `KIT_CONFIG` | found by walking up | explicit path of the config file |
| `KIT_CARGO_ROOT` | repo root, else the first folder with a `Cargo.toml` | the workspace |
| `KIT_CARGO_TARGET_DIR` | cargo's own | shared target folder, used when `CARGO_TARGET_DIR` is unset |
| `KIT_CHECK_FMT`, `KIT_CHECK_CLIPPY` | off, on | `check.sh` options |
| `KIT_CHECK_TARGETS` | none | extra targets: `triple` or `triple:package,package` |
| `KIT_SIM_CRATES` | none (no lint) | deterministic simulation crates |
| `KIT_SIM_RULES`, `KIT_SIM_ALLOW_DEPS`, `KIT_SIM_DENY` | all rules; none; none | what `sim_lint.py` refuses and allows |
| `KIT_TEST_TIMEOUT_S`, `KIT_TEST_JOBS` | 60, 1 | per test limit; tests at once |
| `KIT_TEST_OUT` | `<temp>/kit-tests` | test results |

### Shots, replays, performance, packaging

| Key | Default | Meaning |
|---|---|---|
| `KIT_SHOT_CMD` | none, required for shots | e.g. `cargo run --release -p game -- shot` |
| `KIT_SHOT_VIEWS` | `views.json` beside `shot.py` | named views |
| `KIT_SHOT_SIZE`, `KIT_SHOT_SETTLE`, `KIT_SHOT_DIR` | 1280x720, 8, `docs/shots` | picture defaults |
| `KIT_SHOT_TARGET_DIR`, `KIT_SHOT_TIMEOUT_S` | `<target>/kit-at`, 900 | `--at` builds; limit |
| `KIT_HUMAN_REVIEW_DIR` | `docs/human-review` | where `--pair` writes |
| `KIT_REPLAY_CMD`, `KIT_REPLAY_CMD_B` | none, required; the same | replay command, and a second build to compare with |
| `KIT_REPLAY_DIR`, `KIT_REPLAY_TIMEOUT_S` | `tests/replays`, 600 | replays |
| `KIT_BENCH_CMD`, `KIT_BENCH_TIMEOUT_S` | none, 900 | bench |
| `KIT_PERF_BASELINE`, `KIT_PERF_TOLERANCE_PCT` | `docs/perf-baseline.json`, 10 | baseline and allowed change |
| `KIT_GAME_BIN` | none, required to package | the binary |
| `KIT_PACKAGE_TARGETS` | on Linux `x86_64-pc-windows-gnu`, else the machine's own | targets |
| `KIT_DIST_DIR`, `KIT_PACKAGE_INCLUDE`, `KIT_PACKAGE_README` | `dist`, none, none | output; files shipped beside the exe; text for the zip's README |
| `KIT_PACKAGE_SMOKE_ARGS`, `KIT_PACKAGE_SMOKE_TIMEOUT_S` | none (not smoke-tested), 120 | a run that ends by itself |

### Heavy jobs, agents, worktrees, hooks

| Key | Default | Meaning |
|---|---|---|
| `KIT_HEAVY_LOCK`, `KIT_HEAVY_MIN_FREE_MB` | `<temp>/kit-heavy.lock`, 1500 | lock folder; free memory to wait for |
| `KIT_HEAVY_WAIT_S`, `KIT_HEAVY_MAX_S` | 1800, 2700 | longest wait behind the lock; longest a command may hold it |
| `KIT_HEAVY_STALE_MIN`, `KIT_HEAVY_POLL_S`, `KIT_HEAVY_WAIT_ROUNDS` | 2, 15, 0 | see `heavy.sh` |
| `KIT_MAIN_BRANCH` | `main` | the branch work lands on |
| `KIT_MAX_WORKTREES`, `KIT_MIN_FREE_GB` | 6, 30 | `worktrees.py` limits |
| `KIT_PROMPT_LINES`, `KIT_PROMPT_CHARS` | `3`, `400` | the longest prompt the spawn hook lets an agent have (0 lines: no limit) |
| `KIT_NOT_BUILDERS` | `runner,picture-reviewer,Explore,Plan,web-fetch,claude-code-guide,statusline-setup` | agent types the agent hooks skip |
| `KIT_CHECKLISTS_DIR`, `KIT_CHECKLIST_FILE` | `docs/process/checklists`, its `agent-wrap-up.md` | checklists |
| `KIT_COORDINATOR_DIR` | `docs/process/coordinator` | coordinator notes |
| `KIT_WORK_DAY` | `monday` | the user's working day(s), e.g. `tuesday` or `tue,wed`, or `none` |
| `KIT_CHIME_FILE`, `KIT_STOP_CHIME_PLAYER` | `tools/done-chime.ogg`, `ffplay` | chime (you supply the sound) |
| `KIT_CHIME_WINDOW_HOURS`, `KIT_BUSY_PROCESSES` | 12, `cargo,blender` | what counts as still running |

### Progress, indexes, audits, models, gates

| Key | Default | Meaning |
|---|---|---|
| `KIT_TODO_FILE`, `KIT_TODO_DONE_FILE`, `KIT_TODO_FILES`, `KIT_ARCHIVE_DIR` | `todo.md`, `todo-done.md`, `todo.md,todo-later.md`, `docs/archive` | todo files |
| `KIT_BURNDOWN_WINDOW`, `KIT_BURNDOWN_SLOPE_WEEKS`, `KIT_BURNDOWN_PACE_DAYS` | 5, 4, 14 | `burndown.py` |
| `KIT_README`, `KIT_PROGRESS_DIR` | `README.md`, `docs/progress` | where the burn-down is embedded |
| `KIT_CODE_ROOTS`, `KIT_TEST_ROOTS`, `KIT_ASSET_ROOTS` | the workspace's crates; their tests; `assets` | what the indexes read |
| `KIT_GENERATED_DIR`, `KIT_TOOLS_DIR`, `KIT_TOOL_LINE_MAX` | `docs/generated`, `tools`, 160 | generated docs |
| `KIT_ONBOARDING_TEMPLATE`, `KIT_ONBOARDING_NOTES`, `KIT_CONSOLE_FILE`, `KIT_LINES_FILE` | bundled, none, none, none | onboarding and string extras |
| `KIT_LOC_API`, `KIT_DEV_ONLY` | `tr(`, `t(`, `loc::get`...; tests, tools, benches, console | `find_strings.py` |
| `KIT_SEARCH_ROOTS`, `KIT_SEARCH_SKIP`, `KIT_SEARCH_TEXT_EXT`, `KIT_SEARCH_LIMIT`, `KIT_DCC_EXTS` | see `asset_search.py` | search |
| `KIT_MODELS_DIR`, `KIT_BLENDER_EXE`, `KIT_LOD_TIMEOUT_S` | `assets`, `blender` on PATH, 600 | Blender scripts |
| `KIT_BLEND_SUMMARY`, `KIT_BLEND_LOCK`, `KIT_BLEND_TIMEOUT_S`, `KIT_BLEND_WAIT_S` | see `asset_search.py` | `.blend` summaries |
| `KIT_GATED_FILE`, `KIT_REVIEW_DIR`, `KIT_LANDMARK_CHECK` | none, `docs/test-runs/picture-review`, none | `pre_commit_gate.sh` |

## Developing the kit

```
python -m unittest discover -s tests -v
```

The tests copy `tests/fixture` to a temp folder, install the kit into it and run the tools there.

## License

MIT, see `LICENSE`.
