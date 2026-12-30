# Changelog

## Unreleased

- `heavy.sh` is a fair queue: who came first goes first, dead waiters are swept away, `--status` lists who waits, and a waiter says how many are ahead. It looks every 5 seconds instead of 15.
- **An agent's prompt is three lines:** common-knowledge, the brief of its type, the ids of its todo boxes. The spawn hook refuses a longer one (`KIT_PROMPT_LINES`, `KIT_PROMPT_CHARS`); what is particular to the task stands in the box. New sample `docs/agents/reviewer-brief.md`; the builder's brief has "Your lane" and "Talk".
- The exit hook finds an agent's lane by its own commands, so it hands over the remade index there too, and lets a reviewer go without the builder's list.
- Builders and reviewers are plain agents that take messages, not agents inside a workflow.
- New `process/lane.sh`: a builder's worktree, branch and a target folder copied from the last merged lane, incremental caches included, and a clean-up that refuses while work would be lost. Every lane may use all cores, and one more lane than cores is refused. `lane.sh env NAME` finds a lane's env file from anywhere. A lane keeps the game as it was at its start (`$LANE_SCRATCH/before/`), so a "before" picture needs no build of an old commit.
- `check.sh` no longer runs `cargo check` before clippy, which holds all of it; `--no-clippy` runs `cargo check` alone.
- `shot.py` takes many views and cameras in one start of a game that can (`PICTURE` lines), and `--pair` counts the pixels that differ.
- `shot.py --do FILE` drives the game before the picture, for a game whose shot command takes it, and `--save` keeps the state: no throwaway test for a picture of a screen. `--state`, `--hud` and `--time` after a view now hold for that view only; before the first, for all.
- `engine-workflow.md`: line tables only, a disk cache for what a start bakes, how to make slow tests quick.
- `burndown.py` links its charts relative to the file that shows them.
- Samples: "Time: the machine is the bottleneck" in common-knowledge; how many builders by what the machine was measured to carry; who runs which tests in a workflow; big boxes in steps that merge.
- `package.py` starts Wine without `TMPDIR`. With it set, Wine 9 on Ubuntu 24.04 crashed at the start, so the smoke test was never run there.

## 0.1.0

Ported from claude-unity-gamedev-workflow 0.8.0, for Rust games with an in-house, code-first engine.

- Kept: the working rules and their reasons (builders and escalation, briefs, worktrees, yes/no checklists shown by hooks, todo files and box ids, week rituals, playtest forecast, the in-game report key, human review, the picture-review tier, ledgers, burn-down, chime, coordinator notes in the repo, privacy and money rules, one heavy job at a time).
- Replaced: the editor, its bridge, the service queue and its agent, the C# tooling and the editor tests by headless engine tools: `check.sh`, `tests.py`, `shot.py`, `replay.py`, `perf.py`, `sim_lint.py`, `package.sh`, a lineup contract and a Haiku `runner` agent. `references/engine-workflow.md` replaces the editor workflow.
- New: `install.py --hooks` and `--dry-run`, cloud-session support (silent chime, `KIT_MAIN_BRANCH`), a test suite with a cargo fixture and CI on Ubuntu and Windows.
- The repository was first created under a name with "rattle" in it, when the game it was for was going to use that language; the plan changed to plain Rust before the first release.
