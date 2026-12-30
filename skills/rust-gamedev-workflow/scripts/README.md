# Kit scripts

What `install.py` copies to `<repo>/tools/`; the folders keep their places, and every Python script finds `kitconfig.py` by walking up. Each file starts with a header: what it does, how to run it, what it needs. Settings are read through `kitconfig.py`: environment variable, then `kit.config.json`, then the default (the top-level README lists every key).

Needs: Python 3.8+ (`python3` or `python`); bash (Git Bash on Windows) for the `.sh`; git and cargo; Pillow for `shot.py`'s checks and pairs; Blender 3.6+ for `blender/`.

## Settings and the heavy lock

| Path | What it does | Run |
|---|---|---|
| `kitconfig.py` | Every setting: environment, then `kit.config.json`, then the default. | `python kitconfig.py show` |
| `rustlex.py` | A small reader of Rust text (comments and strings blanked, test lines, items, purpose lines) used by the lint and the indexes. Not a compiler. | imported |
| `heavy.sh` | One heavy job at a time, machine-wide: wait for free RAM, then the lock; a dead holder's lock is taken over, a live one's never. | `bash heavy.sh <cmd...>`, `--status` |

## Engine tools (`engine/`)

| Path | What it does | Run |
|---|---|---|
| `engine/check.sh` | The fast gate: optional fmt, `cargo check`, clippy with warnings denied, extra targets, sim lint. Ends `CHECK OK` or `CHECK FAILED`. | `bash check.sh [--fmt] [--no-clippy]` |
| `engine/tests.py` | Tests of the packages the diff touches (or named ones), each with its own time limit; ignored or skipped is NOT CHECKED. | `python tests.py [names] [-p pkg] [--all] [--list]` |
| `engine/shot.py` | Pictures through the game's headless `shot` command: named views or a camera, an older commit (`--at`), a before/after pair with the count of differing pixels; refuses a blank picture. Name several views in one call: a game that can loads once. | `python shot.py --view door`, `--pair main --box 4-2` |
| `engine/views.json` | Named views for `shot.py` (an example: write your own). | |
| `engine/replay.py` | Runs each replay twice and compares state hashes with each other and with the blessed ones. | `python replay.py [files] [--bless]` |
| `engine/perf.py` | Runs the game's `bench` and compares with a baseline from the same machine and adapter. | `python perf.py [--update] [--repeat 3]` |
| `engine/sim_lint.py` | Lint for the deterministic simulation crates: outside dependencies, `unsafe`, std float maths, hash order, clocks, threads, panics. | `python sim_lint.py [--selftest]` |
| `engine/package.sh`, `package.py` | Release exe (Windows by default), DLL import check, zip with README and version, smoke test where possible, SHA-256. | `bash package.sh [--target T]` |
| `engine/test_times_html.py` | Test times as one sortable HTML page, from `tests.py`'s results. | `python test_times_html.py` |
| `engine/review/run.py`, `views.json` | The picture-review tier: shoot every fixed view and pair it with the last run's picture for the reviewer agent. | `python run.py [group]` |
| `engine/lineup/README.md` | The contract for a lineup scene (every model, material and machine state on pads). | |

## Audits, indexes, search

| Path | What it does | Run |
|---|---|---|
| `audit/dupes.py`, `near_dupes.py` | Duplicate and near-duplicate code. Leads, not a delete list. | `python dupes.py` |
| `audit/find_strings.py` | String literals by kind: finds player-visible text not yet in the translation file (`KIT_LOC_API`). | `python find_strings.py [--csv out.csv]` |
| `index/code_index.py`, `asset_index.py` | Index of every item by folder; of every asset with its size and what names it. | `python asset_index.py [--check]` |
| `index/generate-onboarding.py`, `derelict_scan.py` | Onboarding map from each file's purpose line; types nothing seems to use. | `python generate-onboarding.py [--check]` |
| `search/asset_search.py` | Find an asset's files, code, tests, tools and docs without an agent. | `python asset_search.py <name>` |

## Process, hooks, progress

| Path | What it does | Run |
|---|---|---|
| `process/lane.sh` | A builder's lane: `start` makes worktree, branch and a target folder with the outside crates built already (seconds instead of minutes), and gives it a core of its own or refuses; `hold` and `go` give the core back and take one; `done` takes them away once merged; `list` shows each. | `bash lane.sh start NAME --in DIR` |
| `process/worktrees.py` | Lists agent worktrees; `--clean` removes merged, clean ones; exits 1 past the limits. | `python worktrees.py [--clean --keep id]` |
| `process/commit_on_main.sh` | Commit and push exact paths on the main branch under the heavy lock. | `bash commit_on_main.sh "message" path...` |
| `process/move_done.py` | Week wrap-up: ticked work moves to the week's archive file; open boxes get their ids. Dry run by default. | `python move_done.py [--apply]` |
| `process/drive_upload.py` | Resumable upload of one file to Google Drive with gcloud's sign-in; never prints the token. | `python drive_upload.py <path> <quota-project>` |
| `progress/burndown.py` | Burn-down and playtest-note charts from the todo files' git history; needs matplotlib (`--print` does not). | `python burndown.py [--print]` |
| `hooks/py.sh` | Runs a hook script with whichever Python works; any failure is swallowed, exit 0. | used by `settings.json` |
| `hooks/checklists.py` | Shows the matching yes/no checklist at its moment. Only adds context. | `session`, `spawn`, `agent-start`, `bash`, `prompt`, `cleanup` |
| `hooks/agent_exit_checklist.py` | SubagentStop: holds a builder back once with the wrap-up list. | hook |
| `hooks/chime_when_idle.py` | One chime when nothing is running; silent in a cloud session or without a player. | hook; `--check <transcript>` |
| `hooks/pre_commit_gate.sh` | Git pre-commit: a rebuilt generated file needs a review newer than it with no WRONG row. | from `.git/hooks/pre-commit` |

## Models, audio, textures

Blender scripts run in the background on the CPU or the chosen GPU. **They were carried over from the source kit and not run for this port**; try each on a copy of a model first.

| Path | What it does |
|---|---|
| `blender/weld_and_clean.py`, `model_check.py` | Merge by distance and clean a mesh; quality check and four-side render of a bought or generated model, optional glTF export. |
| `blender/base_origin.py`, `mesh_extent.py`, `check_inside_out.py`, `make_lods.py` | Origin at the base; extents; faces turned inward; LOD copies. |
| `blender/model_still.py`, `fbx_contents.py`, `inspect/*.py` | A still of a model; what an FBX holds; one-purpose looks. |
| `audio/lead_silence.py` | Clips with the most silence before they start (numpy, ffmpeg). |
| `textures/fetch_ambientcg.py` | CC0 material sets from ambientCG with a ledger line each. Run with `python -I`. |
