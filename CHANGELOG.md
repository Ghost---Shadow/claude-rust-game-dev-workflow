# Changelog

## Unreleased

- `package.py` starts Wine without `TMPDIR`. With it set, Wine 9 on Ubuntu 24.04 crashed at the start, so the smoke test was never run there.

## 0.1.0

Ported from claude-unity-gamedev-workflow 0.8.0, for Rust games with an in-house, code-first engine.

- Kept: the working rules and their reasons (builders and escalation, briefs, worktrees, yes/no checklists shown by hooks, todo files and box ids, week rituals, playtest forecast, the in-game report key, human review, the picture-review tier, ledgers, burn-down, chime, coordinator notes in the repo, privacy and money rules, one heavy job at a time).
- Replaced: the editor, its bridge, the service queue and its agent, the C# tooling and the editor tests by headless engine tools: `check.sh`, `tests.py`, `shot.py`, `replay.py`, `perf.py`, `sim_lint.py`, `package.sh`, a lineup contract and a Haiku `runner` agent. `references/engine-workflow.md` replaces the editor workflow.
- New: `install.py --hooks` and `--dry-run`, cloud-session support (silent chime, `KIT_MAIN_BRANCH`), a test suite with a cargo fixture and CI on Ubuntu and Windows.
- The repository was first created under a name with "rattle" in it, when the game it was for was going to use that language; the plan changed to plain Rust before the first release.
