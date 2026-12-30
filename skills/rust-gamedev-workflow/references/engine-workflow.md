# Engine workflow: a game that is all code

How a Rust game with an in-house or code-first engine is built, run, looked at and measured by sessions that cannot see
the screen. There is no editor. **The rule behind everything: the game is code and runs headless, so every claim is
checked by running it: a build, a test, a replay or a picture.**

## 1. The commands the game must offer

Build these in the first week. The kit's tools only call them; a feature they cannot reach gets the flag, save or debug
command that reaches it.

| Command | Contract | Tool |
|---|---|---|
| `shot` | `--camera x,y,z,yaw,pitch[,fov]` or `--view NAME`, `--size WxH`, `--settle N`, `--out F.png`, optional `--state SAVE`, `--hud`, `--time T`. Renders headless, writes the PNG, exits 0. | `tools/engine/shot.py` (`KIT_SHOT_CMD`) |
| `replay` | `--replay FILE`: plays recorded inputs headless, prints `STATE_HASH [tick] <hex>` lines, exits 0. | `tools/engine/replay.py` (`KIT_REPLAY_CMD`) |
| `bench` | prints `BENCH <name> <number> [unit]` lines (lower is better, except names ending `_fps`, `_per_s`, `_throughput`). | `tools/engine/perf.py` (`KIT_BENCH_CMD`) |
| something that exits | `--version`, or any run that ends by itself, for the packaged build's smoke test. | `tools/engine/package.sh` (`KIT_PACKAGE_SMOKE_ARGS`) |

`shot`, `replay` and `bench` print `ADAPTER <name>` so that a picture or a number says what drew it. Yaw 0 looks along +z,
pitch positive looks down. The same arguments on the same commit give the same picture: fixed seed, fixed clock.

**Playing on a copy.** Every agent run (shot with a state, bot, replay, bench) reads and writes a save folder of its own,
given by a flag or an environment variable, never the user's. Make that the default whenever no window is opened.

## 2. The loop for one change

1. Write the rule as a plain function or type, and its test (`python tools/engine/tests.py <name>`).
2. `bash tools/engine/check.sh` ends `CHECK OK`: `cargo check`, clippy with warnings denied, the extra targets of
   `KIT_CHECK_TARGETS`, and the simulation lint.
3. Simulation changed: `python tools/engine/replay.py`. A changed hash is a finding; `--bless` only when the change was
   meant.
4. Anything visible changed: `python tools/engine/shot.py --view <name>`, and **read the picture** at full size.
5. Speed matters here: `bash tools/heavy.sh python tools/engine/perf.py` on the machine the baseline was made on.
6. Commit exact paths. The merge repeats 2 to 4 on the merged tree.

A tool's last line is its verdict. An ignored or skipped test, a missing baseline, a smoke test that could not run are
NOT CHECKED; say so in those words.

## 3. Building, target folders and disk

- **One heavy job at a time**: release builds, full test runs, bakes, benches and packaging go through
  `bash tools/heavy.sh`. A crate's own tests, the fast gate and one shot usually need not.
- **Worktrees and `target/`.** By default every worktree builds into its own `target/`: safe and independent, but each
  costs gigabytes and a first build from nothing. One shared folder (`CARGO_TARGET_DIR`, or `KIT_CARGO_TARGET_DIR`) saves
  both, with two costs: cargo locks the folder, so builds queue ("Blocking waiting for file lock on build directory"), and
  two checkouts of the same crate share fingerprints by their paths inside the workspace, so one checkout's binary can be
  taken for the other's. Share it only when builders take turns, and never to build "another commit for comparison":
  `shot.py --at` keeps its own folder for that reason. Say which commit a binary was built from.
- **`[profile.dev] debug = "line-tables-only"`** is worth trying first: in one game a changed line was a binary in 3 s
  instead of 10, and target folders shrank. Keep incremental builds on.
- **A disk cache for what a start bakes** (textures, probe maps, occlusion): on a software renderer it cut the processor
  time of a second picture to about a tenth. For developers only, never in a player's window. The name of an entry hashes
  every input, the engine's own sources included; a damaged or short entry counts as missing; an environment variable turns
  it off, and `perf.py` runs without it if you set that in its environment. Test that a changed input gives a new entry.
- **Slow tests:** profile before cutting any (`valgrind --tool=callgrind` works where `perf` is missing). In one game the
  whole suite's processor time halved with no case dropped: catalogues were rebuilt for each test, and near-checks measured
  everything. Compare old and new binaries in the same minute, because a busy machine doubles processor time too.
- **sccache** is optional. It mostly saves rebuilding dependencies in new worktrees; it does not cache incremental builds
  or linking. Add it only after timing shows the gain.
- **`cargo clean` rules.** Not as a fix for a confusing error before you have read the error. Allowed: low disk (clean the
  merged worktrees first, `python tools/process/worktrees.py --clean`), a toolchain upgrade, or proof that the folder is
  stale (a binary that does not match its sources). Prefer `cargo clean -p <crate>`. Never clean a shared folder while
  another build could be using it.
- Keep a `Cargo.lock` in the repo, so every machine builds the same dependency versions.
- A debug build of an engine is often too slow to look at. Set `[profile.dev.package."*"] opt-level = 2` (dependencies
  optimised, your code quick to rebuild) before reaching for release.

## 4. Headless GPU

A cloud session or CI usually has no GPU. A software rasteriser (on Linux, Mesa's lavapipe for Vulkan, llvmpipe for
OpenGL) lets shots run there; if your engine honours them, `WGPU_ADAPTER_NAME` and `WGPU_BACKEND` pick the adapter.

What a software rasteriser **can** tell you: the scene is there, the camera looks where you think, shaders compile and
pipelines are accepted, nothing is grossly wrong.

What it **cannot** tell you:
- **performance**: its timings mean nothing for any GPU;
- **driver and vendor bugs**;
- **precision** differences (depth fighting, derivative artefacts, filtering) that show only on real hardware;
- **features, formats and limits** the target GPU lacks or has (it may support more, or less, than the player's card).

So: looks are reviewed where they are convenient, compared only between runs of the same adapter, and checked on the
target hardware before a playtest; speed is measured only on the target hardware. A test that needs a GPU prints
`SKIP: no adapter` where there is none, and is then NOT CHECKED.

## 5. GPU limits per tier

Name the tiers you support (for example: minimum, recommended) and write their limits down as code: the limits the device
is requested with, texture sizes, buffer sizes, bind groups, features. Request the tier's limits even on a better card, so
that a limit broken is found on the developer's machine and not the player's. Run shots and the bench once per tier. A web
or old-hardware target has much lower limits than a desktop default: decide early, because it shapes the renderer.

## 6. Shader hot reload

Reload shaders (and data files) while the game runs, in debug builds only:
- on a compile error keep the last good pipeline and print the error; never crash, never draw black silently;
- log every reload, so a bug seen after one can be recognised as possibly the reload's;
- headless commands load from the same files and never watch them;
- a test creates every pipeline headless, because a shader error is not a `cargo check` error;
- CPU structs that shaders read are pinned by a test on their size and field offsets.

## 7. The picture pipeline and its traps

- **Temporal effects need settle frames** (anti-aliasing with history, temporal upscaling, screen-space reflections).
  `--settle N`; find the smallest N that is stable and set `KIT_SHOT_SETTLE`.
- **Probes and exposure need to converge**: reflection probes are captured, auto-exposure adapts over time. A shot either
  waits for them or fixes them. An unconverged interior is dark or noisy.
- **A comparable pair** has the same camera, size, seed, clock, save, quality tier, settle count and adapter. Change one
  thing. `shot.py --pair <rev> --box <id>` takes both and writes the human-review entry.
- **A blank picture is a failure**, not a picture: `shot.py` refuses it.
- **The camera may be inside something**, under the floor or looking away: read the picture before claiming the subject.
- **A still cannot show motion, flicker, feel or sound.** Say so; shoot a short sequence, or leave it to a playtest.
- Contact sheets hide detail. One picture per read, at full size.

Named views live in `tools/engine/views.json`, the review tier's in `tools/engine/review/views.json`, the lineup scene's
contract in `tools/engine/lineup/README.md`.

## 8. The testing pyramid for a code-first game

Cheapest and most of them first:
1. **Pure simulation tests**: rules on plain data, no window, no GPU, milliseconds each. The simulation is its own crate
   with no engine dependencies so that this stays true (`tools/engine/sim_lint.py`).
2. **Autopilot and bot runs**: a scripted player drives the real loop headless and asserts what should happen.
3. **Property and fuzz tests**: save loading, parsers, geometry, the economy: random inputs, invariants that must hold,
   a failing seed kept as a test.
4. **Replay determinism**: recorded inputs give the same state hash, twice, and across debug and release or two targets
   (`KIT_REPLAY_CMD_B`).
5. **Golden pictures with a tolerance**: a few fixed views compared pixel-wise with an allowed difference, per adapter.
   Keep them few: every intended look change re-blesses them.
6. **Human play**, only after the above. The user's playtest is the smoke test; do not spend it on what a machine checks.

Every test has a wall-clock limit (`tests.py --timeout`), bounds waits by ticks, plays no sound and writes nothing
outside its own folder.

## 9. The player's build

`bash tools/heavy.sh bash tools/engine/package.sh` builds the release exe (by default a Windows one, cross-compiled from
Linux with mingw-w64 and `rustup target add x86_64-pc-windows-gnu`; on Windows the native target), checks that it imports
only DLLs Windows ships, zips it with a README, the version and commit, smoke-tests it where it can, and prints the size
and SHA-256. With the MSVC toolchain, link the C runtime statically (`-C target-feature=+crt-static`). A cross-built exe
that was not run on Windows has not been run: tell the user that.

The in-game report key (`references/agents-and-workflow.md`, section 8) belongs in the engine before the first playtest.

## 10. Git guard hooks

Several sessions and agents share a checkout. Hooks in `.git/hooks/` are not versioned, so add them again after a fresh
clone:

- `pre-commit` and `pre-merge-commit` that refuse a detached HEAD (a commit there is easily lost):

      #!/bin/sh
      git symbolic-ref -q HEAD >/dev/null || { echo "detached HEAD: check out a branch first"; exit 1; }

- `tools/hooks/pre_commit_gate.sh` as (or called from) `pre-commit`, when a generated file may only be committed after a
  review (`KIT_GATED_FILE`, `KIT_REVIEW_DIR`).
- `tools/process/commit_on_main.sh "message" path...` instead of a bare commit in a shared checkout: it takes the heavy
  lock, checks the branch (`KIT_MAIN_BRANCH`) and commits only the named paths.
