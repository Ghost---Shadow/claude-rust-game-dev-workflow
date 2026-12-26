# Machine limits and standing constraints

The machine's limits, and the rules that hold in every project. Everything machine-specific is a setting (`KIT_*` keys, listed in section 5), not a fact baked into a script: **ask the user once** what the hardware is and record the answers in `kit.config.json` or the environment.

## 1. The machine

- **RAM.** Ask the user how much RAM the machine has and how much headroom they want. The memory threshold is a setting: `KIT_HEAVY_MIN_FREE_MB` (the wait before the heavy lock). Size it to your machine's RAM.
- **The SSD may be the bottleneck.** When RAM runs out the OS pages to disk and everything crawls; full builds, link steps and copied `target/` folders all hammer it. Treat disk writes as a cost (section 2).
- **GPU.** If your machine has an integrated GPU as well as a discrete one, pin shots, benches and offline renders to the discrete one (wgpu: `WGPU_ADAPTER_NAME`, or your engine's own flag) and record the adapter with every picture and number. A machine with no GPU renders in software: the pictures are usable, the timings are not (`references/engine-workflow.md`). For Blender, choose the device explicitly and fail rather than silently fall back to the CPU or the weaker GPU.
- **Long paths can crash a load.** On some OS or driver setups, a binary loaded from a very long path crashes or takes the machine down. The lesson holds even if yours does not: keep every path short (suggestion: under ~250 characters).
  - Put the repo in a short path.
  - Keep worktrees' and target folders' paths short (a worktree's path is longer, and `target/` nests deep).
  - Keep temp and cache folders short; check the length of any new tool's install path.
- **Reboot checks.** After a crash or blue screen, before any git write: `.git/refs/heads/main` must not be NUL bytes (a torn write leaves it as zeros and the next commit corrupts the branch). Check the heavy lock folder is not left stale.
- **No builds while the user plays.** If the game is running without the agent flag, the user is playing: no builds, no full test runs, no benches.

## 2. Memory and heavy jobs

- **One heavy job at a time, machine-wide**: `bash tools/heavy.sh <cmd>`. It first waits until `KIT_HEAVY_MIN_FREE_MB` is available (free plus standby), then takes a mkdir lock (`KIT_HEAVY_LOCK`, in the OS temp folder by default) that records its holder's pid and command, then runs the command. The wait is before the lock: one job waiting on RAM once stalled every other job. **The wait for memory never gives up** (`KIT_HEAVY_WAIT_ROUNDS` 0, the default): a job that fell through after a timeout ran anyway and paged. Behind the lock a waiter does give up, after `KIT_HEAVY_WAIT_S` (30 minutes), naming the holder (exit 75), and a holder's command is stopped after `KIT_HEAVY_MAX_S` (45 minutes, exit 124): a longer job sets it higher for itself. A waiter takes the lock over only when the holder's **process is gone** (crashed, killed, a reboot), never by the lock's age, so a long build is never run over; a lock with no holder record is taken over after `KIT_HEAVY_STALE_MIN` minutes (2). It says on stderr every 5 minutes what it waits for and who holds the lock, and `bash tools/heavy.sh --status` prints the holder, whether it is alive and the free memory. Heavy: release builds and packaging, full test runs, bakes, benches, big renders, a DCC-tool bake.
- **No parallel heavy jobs hidden inside one command.** Merge asset batches first, bake once per round. Don't copy `target/` folders around (they cost minutes of SSD writes and gigabytes). On a small machine limit cargo (`CARGO_BUILD_JOBS`) so that a second session stays usable.
- **Build only the delta** (`build-only-the-delta`): bakes and generators compare, then apply only what changed; churn in a rebuild's diff is a bug.
- **Disk.** Every worktree with its own `target/` takes many GB; watch it (`tools/process/worktrees.py`) and `cargo clean` by the rules in `references/engine-workflow.md`.
- **Every test has a wall-clock limit** (`tools/engine/tests.py --timeout`): a hung test must not hold the machine.
- A very large generated file in git is the line: split it or generate it at build time, never git LFS.

## 3. Timeouts and stopping jobs

- **Timeout on every command** (`timeout 600 python ...`, the `timeout` parameter of the tool call). A hung job holds the heavy lock.
- Background long jobs (`run_in_background`) and read the result when it lands. **Never `&` a batch script in a foreground call** (it is orphaned and keeps holding the lock of the target folder).
- To stop a runaway job, stop the whole tree (the wrapper shell, cargo, rustc and the game it started): match process command lines for this project's path. **Never kill the user's running game, and never stop a process you did not start.**
- "Blocking waiting for file lock on build directory" means another cargo is using that target folder (often the editor's rust-analyzer): wait, or use your own target folder; do not delete the lock file.
- Never edit source files in a checkout while a build or a test run is going in it.

## 4. The user's standing constraints

These hold regardless of the task.

### Privacy
- **The user's name never appears in a shipped game, its credits, files or store text.** A tool that proposes the name for a credit line gets overruled.
- **No personal details to outside services**: not the name, the email, the machine's user folder, private notes. A request to an outside service (an API, an upload, a search) uses generic client names. If a service asks for contact details automatically, give none and ask.
- In kit files and memory seeds, paths use `<user>`, never a real account name.

### Money and payments
- **Never enter, ask for or store a credit card or any payment details.** A paid thing the request needs (a package, a generation, a licence) is bought by the user; the agent says what and where, then waits or does the free part. A download the user's request needs is its own yes: do it and say so.
- Payments, tax, ID and bank data, store agreements and age-rating forms go in `todo-human.md`: the user's own steps.
- Never click through a purchase, a trial or an account creation.

### Secrets
- **Never print an API key or a token.** Keys live in environment variables (user-level, outside the repo); code reads them from the environment and never has a default or a hardcoded key name.
- Read a token file only for what is needed; do not paste its content into a prompt, a log, a commit or an agent brief.
- A secret that appears in output is not repeated in the reply; say where it was.

### Git
- Commit and push straight on `main` when work is done and checked; **always push after a commit**. Docs count as work. (A session told to work on a given branch: that branch is its `main`, `KIT_MAIN_BRANCH`.)
- **Stage exact paths.** Never `git commit -a`, `git add -A` or `git add .`. Read `git status` first: another session's files or the user's notes are often in the tree.
- Never `git lfs`.
- Never commit the user's own notes file (`playtest-issues.md`) unless asked.
- End commit messages with the Co-Authored-By line the session gives you.
- Only reusable scripts (they take arguments, hold no machine paths) go in `tools/`; one-off probes and patches stay in the scratchpad.
- A commit made while the checkout is on a detached HEAD or another branch lands in the wrong place: `tools/process/commit_on_main.sh` refuses it.

### Tools and the screen
- **If the user says a tool must never run** (for example anything that enumerates printers), obey it; ask once for the reason if it is not obvious, and record it.
- **Never capture the whole screen.** Capture the game's own headless render (`shot.py`).
- On Windows, use `bash` for scripts that need POSIX tools and PowerShell for Windows ones; do not mix quoting rules (see `scripting-on-windows` in `references/coordinator-seeds.md`).
- A dialog that waits for a click blocks a headless run for ever: the game's agent commands never open one, and every command has a timeout.

### The user's own steps
- Things only the user can do (play-testing, store forms, payment, signing in, a decision between their own designs) are listed, not attempted. Put them in `todo-human.md` with what exactly is needed.
- Do not ask permission questions for project work: the session may run in bypass-permissions mode and the user does not want a prompt for a normal edit. A needed download is its own yes. A real question is one only the user can answer.

### Taste
- Look, tone, banned words and the like are the user's own: see `references/art-and-taste.template.md`. They are not rules of this kit.

## 5. Quick reference

| Situation | Rule |
|---|---|
| Starting any heavy job | `bash tools/heavy.sh <cmd>`, with a timeout |
| Release build, package, full test run, bake | `bash tools/heavy.sh <cmd>`, one at a time |
| Fast gate, a few tests, one picture | `tools/engine/check.sh`, `tests.py`, `shot.py` |
| Free RAM under the threshold | stop, wait, do not retry in a loop |
| After a crash | check `main` ref is not NUL, the heavy lock, a stale game or cargo process |
| The user is playing | no builds, no full test runs |
| A path over ~250 characters | shorten it first |
| Anything with payment or a secret | the user's step; never print |

Settings behind this page (env var or `kit.config.json`, see `scripts/kitconfig.py`): `KIT_HEAVY_MIN_FREE_MB`, `KIT_HEAVY_LOCK`, `KIT_HEAVY_STALE_MIN`, `KIT_HEAVY_POLL_S`, `KIT_HEAVY_WAIT_ROUNDS`, `KIT_HEAVY_WAIT_S`, `KIT_HEAVY_MAX_S`, `KIT_MIN_FREE_GB` (disk free for worktrees), `KIT_MAX_WORKTREES`.
