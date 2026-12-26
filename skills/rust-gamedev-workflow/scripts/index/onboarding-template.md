# Onboarding: where things are

*For an agent new to {{project-name}}. Read "Rules" in full, then use the code map and `docs/generated/code-index.md` to find what your task needs and open only those files. When in doubt the code wins: fix this template if it is wrong.*

*Made by `python tools/index/generate-onboarding.py`: don't edit `docs/generated/onboarding.md` by hand. The prose is `tools/index/onboarding-template.md` (edit that); the code map is each source file's first `//!` or `// Purpose:` line; the test helpers and the tools list are read from the code.*

## What the project is

<!-- Fill in: two or three lines (genre, the engine's graphics API, platforms) and where the design docs live. -->
{{project-name}} is a Rust game with its own code-first engine: no editor, everything runs headless. Design and story: `README.md` and `docs/`.

## Rules

<!-- Fill in or point at CLAUDE.md: the rules every agent must read before touching code. -->
- Read `CLAUDE.md` and `docs/agents/common-knowledge-and-mistakes.md` first. Then the box for your task in `todo.md`.
- Every source file's first line is `//! <one line, 140 characters at most>` (`// Purpose:` in a shader). The code map below is made from it.
- A new rule or gotcha goes in the doc it belongs to, not in your report.

## Read first, by task

| You're doing | Read |
|---|---|
| Anything | The rules above, then your box in `todo.md` |
| Finding a type or function | `docs/generated/code-index.md`: every public item and the test files that name each type. Grep it, don't read it: `grep -n "struct Inventory" docs/generated/code-index.md` |
| Finding the tests for a change | "Test helpers" below; `python tools/engine/tests.py --list` names the packages the diff touches |
| Finding an asset, a source file or a doc by name | `python tools/search/asset_search.py <name>`: one go, no agent needed |
| Code nothing uses | `python tools/index/derelict_scan.py`, then read its leads: they are leads, not verdicts |
| Getting a picture | "How to see it" below, and `docs/process/picture-review.md` |

## How to check, test and see it

- `bash tools/engine/check.sh` is the fast gate: run it before every commit. It ends `CHECK OK` or `CHECK FAILED`.
- A new check is a test of plain logic in the crate it checks. `python tools/engine/tests.py` runs the packages your diff touches; name tests or `-p <package>` for less, and put `--all` under `bash tools/heavy.sh`.
- `python tools/engine/replay.py` is the determinism gate; run it after any change to the simulation.

## How to see it

- `python tools/engine/shot.py --view <name>` (or `--camera x,y,z,yaw,pitch`) takes a picture headless; `--list` names the views; `--pair <rev-before> --box <id>` makes the before/after for human review.
- Look at every picture at full size before saying a look is done.

## Folder map

Every source file's purpose, by folder.

{{code-map}}

## Test helpers

Test support files (no tests of their own). Use them before writing your own scan or stager.

{{test-helpers}}

## Tools

Everything under `tools/`, grouped by folder, each with its command.

{{tools-map}}
