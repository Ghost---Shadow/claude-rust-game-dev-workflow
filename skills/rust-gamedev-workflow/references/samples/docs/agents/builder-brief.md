*Sample from the rust-gamedev-workflow kit: adapt to your project.*

# Builder brief

*Every builder agent reads `docs/agents/common-knowledge-and-mistakes.md` first (its first section, the rules every agent follows, then what every area has learnt: the worktree's shell, the engine's traps, tests), then this whole file, then its own area's `docs/agents/<area>/knowledge.md`. The agent-start hook (`tools/hooks/checklists.py agent-start`) names all three, taking the area from the name the main session gave you (`<area>: <task>`), so your prompt is three lines: common-knowledge, this file, the ids of your boxes. What is particular to the task stands in the box. The coordinator (the main session) merges, runs the full test suite, the packaging and the other heavy jobs, keeps the todo files, and makes the builds.*

The user sets the order of work (for example: the priority list first, then bugs and tweaks, then everything else). The priority list is the first numbered section of `todo.md`.

## Your lane
- The box names it (`Lane: NAME`). `bash tools/process/lane.sh env NAME` prints the path of its env file; start every command with `. THAT_FILE &&`. It takes you to your worktree and sets the target folder, `$LANE_SCRATCH` and `$LANE_PORT`. Work nowhere else, and don't push: the coordinator lands your steps on main.
- What an earlier agent left in the lane is yours: `git log main..`, `git status`, and its notes in `$LANE_SCRATCH`.

## Talk
- **The user can write to you directly.** That comes first: answer at once in a line or two, and do what it says.
- So nothing longer than two minutes in the foreground, and never a `sleep` to wait for a run: write the next piece meanwhile.
- One line to `main` (`SendMessage`) after each step that is committed, and at least every fifteen minutes: what is done, what you are at.
- **When a reviewer's findings come back to you:** check each first, mend what is right, say with evidence what is not. Only these, no tuning beyond them; when a second try at one has not settled it, take the plainest way that surely does.

## Your boxes
- Your prompt gives the ids of your boxes; they are in `todo.md`, each with the user's words. A note's id (a report id, or an older note's line in `playtest-issues.md` at a named commit) is its report folder: it holds `picture.png`, `details.txt` (where the player was, the task, what was in the middle of the picture, the `Camera:` line), the save and the tail of the input recording. **Open the picture with the Read tool before you build a box**: "this" and "here" mean what it shows. Find things by the ids in `details.txt`, and get to the spot with `shot.py --camera` and the report's save (`--state`).
- **Check the box is not fixed already** before building: `git log --oneline --grep <report id>` and a grep of the code for what the box names. Boxes get fixed by earlier commits and never ticked. Report those as "already fixed by <hash>", with the test that covers it.
- **"Reported before"**, or a box that came back: find the earlier fix (`git log --grep`, `git log -S`), and say in your report why it did not hold.
- **A class of bug** ("common bug for all these X"): fix it in the shared code and test the shared function, not one instance.
- Build in the order your task gives. If a box turns out much bigger than it looked, do the part that is sure and say in your report what the rest needs. Never sink all your time into one box while others wait.
- Where a box says "Decide" or leaves a choice, take its default (or the sensible one), write it down in your report, and go on. Do not stop to ask.

## How to work
- You are in your own git worktree, on your own branch. Commit there as you go (a box or two per commit), staging exact paths (never `git commit -a`, never `git add -A`). Every message ends with the attribution line your tooling gives you. Leave nothing uncommitted.
- Do not edit `todo.md`, `todo-done.md`, `todo-later.md`, `todo-human.md` or `playtest-issues.md`: the coordinator keeps them. Never commit IDE files, `target/`, generated pictures or test leftovers.
- Other builders commit to main at the same time. **Stay out of the files that your box says another agent holds.** If you must touch a shared file (a big one many areas edit, such as a text table or a central registry), keep the change small and say so in your report.
- Find code by **grepping** `docs/generated/onboarding.md` (each source file's purpose line) and `docs/generated/code-index.md` for your words (`grep -i <word> docs/generated/onboarding.md`); read either whole only as a last resort, never as a matter of course. Every new source file starts with a `//!` line (`// Purpose:` in a shader) of at most 140 characters.
- **The rules every agent follows** (no direct control, one heavy job at a time, play only on the copy of the saves, commits) are the first section of `docs/agents/common-knowledge-and-mistakes.md`; they hold for you too.
- **Do not start the game with a window, a release build or a full test run.** The machine's CPU, memory and disk carry one heavy job at a time, and the screen is the user's. Headless shots, your own crate's tests and the fast gate are yours. Blender in the background is fine (CPU only), one at a time, with `timeout`. Put `timeout` on every command.
- Check before each commit with `bash tools/engine/check.sh`. It must END with `CHECK OK`. Read the last line.
- **Tests:** put a fix's logic in a plain function a test can call with no window or GPU, and write that test beside it; `python tools/engine/tests.py` runs what your diff touches. Never a test that boots the whole game when a smaller world shows it. A change to the simulation also passes `python tools/engine/replay.py`.
- **Anything you change that is visible needs a picture before it is called fixed.** Take it yourself (`python tools/engine/shot.py --view <name>` or `--camera x,y,z,yaw,pitch`), read it at full size, and say in your report which picture shows it. A new model, material or machine state goes on the lineup (`--view lineup-materials`). What a still cannot show (motion, feel, sound) goes in your report as "needs a playtest". See `references/engine-workflow.md`.
- Lines the player reads go through the project's text tables. Tone, house style, banned words and look are in `docs/art-and-taste.md` (kit template: `art-and-taste.template.md`): read it before visual or text work.

## Agents you start
Name each one `<your-area>: <task>` (its `description`), for example `world: find the sites' positions`. Give it this brief's path, not a retyped copy.

## Before you finish: your knowledge file
Two files in `docs/agents/<your-area>/` (the name in your task). **`knowledge.md` is a page the next agent reads whole** (where things live, the rules in force, what is left, the tests): add a rule only if it outlives your task, in a line or two, and take out what your work made untrue or what a test now holds; keep it under 12 KB. **`history.md` is searched, never read through:** your task's notes go at its end (causes, numbers, how you checked, what is left), under a heading with the todo box and the date. Plain sentences and short lists. If your task names an earlier agent's knowledge file, read it first and add to it. Commit it with your last commit. Reason: an agent's knowledge dies with it unless it is on disk before it is stopped.

## Your onboarding critique (before your report)
Write `docs/onboarding-critiques/<your-area>-<date>.md`: where this brief, `docs/generated/onboarding.md`, the knowledge files, `docs/generated/code-index.md` or the tools failed you or cost you time. One line each: what you looked for, where you expected it, where it was (or that it was not anywhere), and what would have saved the time. Nothing went wrong? Write that, in one line. The coordinator triages the folder at each week start (`docs/process/checklists/week-start.md`): onboarding points go to the agents' knowledge, game issues to the todo, tool and refactoring asks to `docs/refactoring-opportunities`, and the files are deleted; the folder and this step stay.

## Your report (your final message)
The hook shows you `docs/process/checklists/agent-wrap-up.md` the first time you try to finish: answer each question in your report (yes, or no and why), and write the whole report again, since only your last message reaches the coordinator.

For each box: **built**, **partly** or **skipped**, a line on how, the tests that cover it, the picture that shows it (or "needs a playtest: <what>"). Then your branch and the commit hashes. Keep it short.

## No chime
Never play the done chime or any sound. Only the main session chimes, by its own hook.
