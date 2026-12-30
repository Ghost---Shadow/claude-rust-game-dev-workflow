*Sample from the rust-gamedev-workflow kit: adapt to your project.*

# Common knowledge and mistakes (every builder)

**Your start: read this file (its first section, the rules every agent follows, first), then the brief of your type (`docs/agents/builder-brief.md` or `docs/agents/reviewer-brief.md`), then `docs/agents/<your-area>/knowledge.md`, then your boxes in `todo.md`.** If the area has a `history.md`, grep it for the names in your ticket: it holds what was tried before. The agent-start hook (`tools/hooks/checklists.py agent-start`) names these three and hands you the rules, so a brief only gives the ticket, in the user's own words, and what is particular to it. Questions for the user: put them in your report (or send a message to the main session); the main session asks the user and answers you. Do not stop to wait: take the sensible default, say so, and go on.

*Read with `builder-brief.md`. What several agents' knowledge files had in common, and the onboarding critiques' points no single area owns. An area's own facts stay in `docs/agents/<area>/knowledge.md`. One line per lesson, with its reason. Add a line each time an agent is sent back for the same cause twice. Replace the `<...>` placeholders with your project's own names (this kit's own lessons are kept as they are).*

## Rules for every agent

The standing rules, for every agent and every brief. A brief doesn't repeat them; it names this file, and the agent-start hook injects this section. A new rule for every agent goes here (not into one brief, and not into private memory). Edit this list to your project: each line is a mistake somebody made.

- **No direct control, ever.** No computer-use tools (screenshots of the screen, clicks, keys, `request_access`), and no driving the user's mouse, keyboard or windows any other way. The game is driven only through its own commands (`shot`, `replay`, `bench`, bot runs). If something is stuck (a hung game, a dialog), stop and say so in your report or by `SendMessage` to the main session; never look at or touch the screen to find out.
- **Checks, shots and tests have their tools** (`tools/engine/check.sh`, `shot.py`, `tests.py`, `replay.py`); a list of them that only needs running and reporting goes to the `runner` agent. Don't write your own way to build or photograph the game beside them.
- **Never a window on the user's screen** for a shot or a test: headless only, while the computer is the user's.
- **Play only on a copy of the saves** (your own save folder, checked first), only for the short check itself. Never write the user's save.
- **One heavy job at a time** (release build, full test run, bake, bench, package) through `tools/heavy.sh`; wait for the lock, never kill another holder's process or delete its lock while it lives. Hold the lock only for the step itself. **The queue can be long** (it waits for `KIT_HEAVY_MIN_FREE_MB` of free memory before it takes the lock): plan every probe into ONE script run under a single hold (`bash tools/heavy.sh bash <script>`) instead of one `heavy.sh` call per run; start it with `run_in_background` and write code meanwhile; never put a `timeout` under 45 minutes on `heavy.sh` (it kills the waiter). It runs whatever the tree holds when its turn comes, so take a "before" from a commit (`shot.py --at <rev>`), not from a tree you are still editing.
- **Leave the machine as you found it:** no game or server still running, no temporary worktree, no leftover debug switch or cheat on by default.
- **The simulation stays deterministic** (no wall clock, no thread order, no `HashMap` order, no std float maths in it): a replay that differs between two runs is a bug, and `sim_lint.py` names the usual causes.
- **The user's hand-finished work** (a clip, pose, model or texture the user finished by hand, or any a commit says they did) is never re-made, re-keyed or copied over ([below](#models-and-animation-blender-or-another-dcc-tool)).
- **Every shell call has a timeout** (background jobs under `timeout --kill-after`, nothing reading stdin unguarded), and nothing that your machine is known to hang on (list those here).
- **Never close or kill the user's running game,** nor any process you did not start. Stop every headless copy you start.
- **The user's own steps stay theirs:** store and legal agreements, payments, tax, ID or bank data.
- **Words and secrets:** the project's banned words and tone are in `docs/art-and-taste.md`; no keys in code; the user's name nowhere in the game; never print an API key or token.
- **Each new source file** starts with a `//!` line (`// Purpose:` in a shader) of at most 140 characters, and is reached from a `mod` line.
- **Never capture the whole screen.**
- **Commits:** exact paths only (never `git add -A` or `commit -a`), the Co-Authored-By line, push; no LFS. Touch only your ticket's files; never revert, stash, reset or check out what someone else changed.
- **No chime:** never play the done chime or any sound; only the main session chimes, by its own hook.
- **Don't spawn agents** unless the brief says so (they count against the two builders).
- **The main session's messages mid-run take effect at once** (a rule change, "leave play now"); say in your report that you followed them.
- **Say plainly what didn't work and what you didn't check** (a test not seen failing on the old code, a view you couldn't shoot); never report a guess as found.
- **A broken area goes to its owner** (its agent or transcript) for questioning, not bisected; failures go back to whoever wrote the code.
- **Checklists:** at your start and wrap-up, go down `docs/process/checklists/agent-start.md`, `build-and-run.md` and `agent-wrap-up.md` (hooks show them too).

## Time: the machine is the bottleneck

*Measured in one project over 23 hours of agents' work on four shared cores: 8 hours went by waiting, 4 on tests, 3 on builds and checks, 2 on pictures. Reading and thinking were a small part.*

- **Run anything over two minutes in the background** and go on with what doesn't need it. A foreground call ends at the tool's limit, and the work is done again.
- **Never `sleep` in a loop to wait** for a job of your own: a background job tells you when it ends. `heavy.sh` waits for the lock itself and says how many are ahead (`--status`), first come first served.
- **Named tests while you work,** straight from cargo, without the lock. The packages you touched once, before the last commit. The whole suite and the replays are the coordinator's at the merge, unless you changed the simulation or your brief asks.
- **A reviewer doesn't run again** what the builder's report shows as run on the same commit. Their time goes into what nobody tried.
- **One script for all probes** that need a changed source, under one hold of the lock; delete its old log first (an old log was once read as the new one).
- Two cargo calls on one target folder wait for each other: that isn't a hang. A tree of another commit never builds into your folder.
- `check.sh` says its result in the **last line** only. Piped through `tail` the exit code is `tail`'s: read the line.
- **All cameras in one call** of the shot command, small while working, full size for the pairs. Keep the binary from before your change (`cp`) and take the "before" with it. Write the camera beside every picture you cite.
- **Where the brief and this file differ, the brief wins** (whether to push, who writes the review page). Don't stop over it.

## Where things live
*(Fill this in for your project; these are the kinds of entries that saved agents the most time.)*

- **A library's API:** grep its source (`~/.cargo/registry/src/*/<crate>-<version>/`, the version from `Cargo.lock`) before designing around a remembered one. A graphics or windowing crate changes its API between versions.
- **Player-facing text:** name the one tool that edits the localisation tables (and the file formats: BOM or none, line endings, which columns). A test that every row is used by code, and every key appears as a literal in code, keeps the tables clean.
- **Generated docs:** `docs/generated/onboarding.md`, `code-index.md` and the like come from a script (`tools/index/generate-onboarding.py`). Leave them for the coordinator to remake after a merge (others change them too).
- **Where a doc lives:** `docs/` holds folders, not loose files. A new doc goes in a folder; when you move one, grep `tools/`, the crates (tests may read ledgers) and the onboarding template for the old path.
- **Test results:** `<OS temp dir>/kit-tests/*.json` (`KIT_TEST_OUT`); each failed test's output is in there, not only the message.
- **The save folder:** where the game writes saves and playtest reports; a test or bot run uses its own folder so it never touches the user's save.
- **Systems that only start in some modes:** list which entry points (game, shot, replay, bench, tests) start which systems. A system that "does nothing" in a test or a shot is usually one the headless path never starts.
- **Loading:** if every load goes through one function, say so; a load change ships with the timing lines to check.
- **Two lists:** where the game keeps a registry (assets, machines, views) and a build or packaging step keeps its own list, say so; a file the game needs must be in both, or better, make it one.
- **Listening to the game:** list the events a feature may subscribe to and the order systems run in; a UI card that clears state on an event can run before you read it, so read in the system that runs first.
- **Host and client (co-op):** say which side owns each system (combat, currency, spawns); a line sent by local code shows only on that screen, so a remote player's action needs a message.
- **The graphics API is behind a seam** (if you may switch backends): it is named in one crate and everything else calls that crate; a lint or the crate graph keeps it out of the simulation.
- **Generated files in the repo:** list the tools that write them; a change there dirties files for the coordinator to commit.
- **Pure logic is testable in seconds:** a rule in the simulation crate runs on real data in a `#[test]` without the engine.

## Traps: what we learnt and will do differently

### The shell in a worktree
- The command guard refuses what it cannot prove stays in the worktree, and not predictably: `cd ... && git`, `git -C`, pipes or loops into git, `$VAR` in a git line, a flag that looks like git's, heredocs (a `python - <<EOF` can pass three times and fail the fourth). Do: one plain command per call from the worktree root; write any script with the Write tool into `<scratchpad>/<your-name>/` and run `python <absolute path>`. Many git calls in one go: a Python script running git through `subprocess`.
- The scratchpad is shared between agents: a bare file name there gets overwritten. Use your own subfolder.
- Python heredocs through Bash can eat backslashes (`\b` becomes a backspace): edit Rust with the Edit tool.
- Python on Windows: open with `newline=''` (and `encoding="utf-8-sig"` where a file has a BOM) or a rewrite flips line endings and makes a whole-file diff. Check `git diff --stat` for whole-file changes.
- A path test for "not the main checkout" cannot be a string prefix: worktrees may live under the main checkout (`.claude/worktrees`).
- A build can die of memory while another agent links: wait for it, do not retry in a loop. "Blocking waiting for file lock on build directory" is another cargo, not a hang.
- **A worktree and the main checkout can share a target folder**, and then one's build can be reused for the other's sources: build a picture of another commit with `shot.py --at`, which keeps its own.
- Never seed, pick or place from a `HashMap`'s order, a pointer or `DefaultHasher` across versions: they can change at every launch or upgrade and differ between co-op partners. Use a hash of your own and an order by id.

### Rust and the engine
- **Never write a moving thing's position directly** when it has collision: go through the movement system, or it passes through walls. Spawning and level loading are the only exceptions.
- **Overflow panics in debug and wraps in release** (unless `overflow-checks` is on): money and counts use `checked_` or `saturating_` operations, and a test runs the edge.
- **A panic takes the game down:** no `unwrap` on data from a file, a save or the player.
- **A save format change needs a version and a test that loads the old file.** `#[serde(default)]` or its hand-written equal for a new field, or old saves stop loading.
- **A shader that fails to compile fails at run time, not in `cargo check`:** a test that builds every pipeline headless keeps it out.
- **A CPU struct and its shader struct must agree on alignment** (a `vec3` is aligned to 16 bytes): pin the size and the offsets with a test.
- **A software rasteriser hides bugs a real GPU shows** (precision, limits, formats) and says nothing about speed.
- A scan over asset files or a saved world misses what is made at run time (generated rooms, spawned props): run it where those are built too.
- Costly calls: never per item per frame. A call that walks every machine or re-uploads a whole buffer belongs in a once-only path or a cached query. Before putting work off, grep for per-frame readers, or the first frame does it anyway.
- A run's log with the same message thousands of times is per-frame work failing: grep for repeats.

### Tests

- **Break code on purpose only in a committed tree,** so that `git diff` is exactly the breakage. Taking over a stopped tree: read its diff first.
- **Say which commit your results are of.** A test run or a picture of the main checkout says nothing about your branch.
- Check the box isn't built already before you start (grep the code for its report ids and the object's name): say so and stop if it is.
- **A box that came back:** read the old test first; it usually shows how the bug slipped past (it read a flag, not the renderers; the nearest point, not the thing).
- **Before trusting the code for a failure,** compare the run's commit with HEAD (`git diff <run> HEAD -- <file>`); `git log -S "<rule's words>"` finds the commit that changed a rule and the tests it left on the old one.
- A process-wide static keeps its value between tests that share a process (`cargo test` runs them in threads of one; `tests.py` gives each its own). A test that is "flaky" by order or by runner is usually this.
- State a save or a world keeps (saved counters, flags, claims): a test builds its own world and resets nothing by hand.
- Many things skip their work far from the player (far-off machines, off-screen actors, far levels of detail): stand the player where play has them before measuring motion.
- A line over the UI's maximum length is shown in parts: compare against the splitter's output, not the raw line.
- A default in a config or data file: test what the loaded value is, not what the code's `Default` says.
- A test may call an outside tool: start it, and print `SKIP: why` if it cannot run (`tests.py` then reports NOT CHECKED).
- **A test that only asserts no panic** is a smoke test: assert what the rule promises.
- Put new tests in a new class named by topic, not into a catch-all class many agents touch at once.
- A "test that lists X" whose list cannot yet be empty: list it, and check only what was fixed. Explicit probes are run by name by the coordinator if your report names them.
- To check what is drawn, read what is drawn (the picture, the buffer read back), not a CPU-side stand-in.
- An asset that waits on a bake: list in your report what waits.

### Models and animation (Blender or another DCC tool)
- **Hand-finished work is the user's.** A clip, pose, model or texture the user posed or finished by hand is never re-made, re-keyed, copied over or "fixed" by a script or a session, even one that generated its first pass. If it looks wrong, write it into the todo with a picture for the user. Mark such data (a custom property such as `hand_finished` on the action or object) and make the generating scripts refuse to write over it; check `git log` on the file for a user-finished commit before touching it.
- Measure with a factory-startup Blender run (no add-ons needed). A script that saves into the asset folder sets `save_version = 0`, so no `.blend1` backup is left behind.
- An action with any F-curve on a bone the rig lacks can be dropped whole by an exporter, so the game loses the clip silently. After a re-rig, remove the dead curves, and list the clips in what was exported.
- Editing a model's mesh leaves its generated LOD copies stale: rerun the LOD tool with its redo flag.
- Generated meshes (from an AI model tool or a scanner) arrive cut into hundreds of pieces at their UV seams: weld by distance before weights or picking a part. Automatic weights fail on a very small mesh: weight a copy scaled up ten times. Keep one frame rate for every clip.

### Working
- **A free camera** is `x,y,z,yaw,pitch` (yaw 0 looks along +z, pitch positive looks down), the same line a bug report writes. Pick the spot from the thing's bounds, not its pivot. Give the shot its settle frames, and the report's save for state.
- Two box notes that disagree: the later section's (or the later agent's) is likelier true; grep the code before believing either.
- A box that needs a new model or clip: build everything else, and name the source file and the action (or the generation prompt) left for the user.
- Preview a merge without touching anything: `git merge-tree --write-tree --name-only HEAD main`.
- "Never delete what anything references": a doc's mention binds only when it is a command someone follows or a record (licences); a list entry is just updated.
- **A clip or model missing after a source file changed: check the export, not the animation.** Before blaming the animation, list what the game loaded; a test can measure an old pose for hours while the new file was never exported.
