*Sample from the rust-gamedev-workflow kit: adapt to your project.*

# The agent brief

*For an agent building one package of the todo. Read all of it before touching anything.*

## How it works

- **One agent at a time on the main repo, or one per worktree** (see `docs/process/worktrees.md`). You build one package; the coordinator (the main session) checks it, runs the tests again, and commits it.
- **Iterate before you report.** Run the tests, take screenshots, look at them, fix and run again, as many rounds as it takes, until each box works and its tests pass (or it truly can't be done here). Don't report after one attempt: a first try that "should work" is the usual source of send-backs.
- **Don't commit or push** unless your brief says so. Leave your work in the working tree. When you're done, report: each box, what you did, the files changed, the tests you ran and their results, and anything left undone and why.
- **Stay in your package.** Change only the files your package says it **owns**. If a box needs something in another package's files, write the request as a box in that package in the todo and move on. A one-line touch outside your files is fine where your box says so. Why: two agents editing one file is how merges break.
- **Decide boxes:** build the default unless it can't work; then pick the least disruptive option consistent with what's built, and say why in your report.

## Never

- **Never start the game in a way that can reach the user's saves.** A test or bot run uses its own save folder; check it first.
- **Never touch the user's running game, or any process you didn't start.** If a build is blocked by another cargo's lock, wait or stop and report it.
- **Never commit, and never stage** generated or personal files: IDE files, `target/`, pictures, and the user's own notes file (list them here for your project).
- **Never print an API key.** Keys live in environment variables or a git-ignored file; refer to them by name only.

## Building and running

- The workspace and its settings come from `kit.config.json` (see `tools/kitconfig.py`). Don't hardcode a path.
- **Check: `bash tools/engine/check.sh`** (format, check, clippy, extra targets, simulation lint). It must end `CHECK OK`.
- **Tests: `python tools/engine/tests.py`** runs the packages your diff touches; `-p <package>` or a name filter for more.
  - **Only the relevant tests.** Never the whole suite; the coordinator runs everything (`--all`, under `tools/heavy.sh`).
  - A test builds the smallest world that shows the rule. A test that needs a GPU says so and prints `SKIP: why` without one.
  - Tests use their own save and temp folders, so one test's state never leaks into the next.
  - Bound waits by ticks or time, not by luck.
- **Memory is tight.** Anything heavy goes through `bash tools/heavy.sh`, one at a time; if it cannot get the lock or the memory, stop and report it; don't retry in a loop.
- **Simulation changes:** `python tools/engine/replay.py`. A changed hash is not blessed by you: report it, with why it changed.
- **Generated files** (baked assets, built worlds): you may regenerate to test, but **don't keep** what the generator writes; say in your report that a rebuild is needed, and the coordinator does it once. Why: big files collide when several agents commit them.
- **Pictures:** `python tools/engine/shot.py --view <name>` (or `--camera`). Read each picture on its own at full size, never a contact sheet. Tests only check that something's there; a picture checks that it looks right.

## Code

- Match the code around you: its comments, names and idiom. Comments say why, in plain sentences.
- Python patch scripts with backslashes in them (Rust `\n` strings) go in a `.py` file, never a bash heredoc.
- **Only reusable scripts are committed.** A script that will be run again (it takes arguments, has no machine paths and isn't tied to one change) goes in `tools/` beside the tool it serves. One-off patches, probes and shell runs stay in the scratchpad and are never committed, in any language. Pictures and logs stay outside the repo.
- Keep a file's line endings when you rewrite it (the todo is LF).
- **When a box is built and tested**, tick it in the todo and write a line for it in the done file: what was done, where it lives, and its test.

## The words (anything a player reads)

- Writing rules: ask the user for their banned words and house style once; list them only in repo docs and the test that scans string literals, never in shipped files.
- Tone, house style, length limits: `docs/art-and-taste.md`.

## Generated assets

- Generated models and textures: every outside asset gets a ledger row (`docs/ledgers/`), and only output you may ship goes in.
- Order for a model: export, load it in the engine, place it in the world, then a picture from the game (and on the lineup).
- No cameras or lights inside a model.
