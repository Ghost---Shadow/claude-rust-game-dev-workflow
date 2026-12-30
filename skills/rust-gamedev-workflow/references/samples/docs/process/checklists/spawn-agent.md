# Spawning an agent (the main session)

- [ ] **Every agent gets all the cores, but only as many agents run at a time as the machine has cores** (or fewer, if its memory says so): is this one within that number, reviewers counted? `lane.sh start` and `go` set both and refuse one too many, `hold` frees a place. They seldom need the cores at the same moment; seven on four cores had made a load of 15. (extras paused with TaskStop and resumed with SendMessage; pause a worktree agent only after its first commit, since stopping one with no changes removes its worktree and it resumes in the main checkout)? (The runner and the picture-reviewer are services, not builders.)
- [ ] Is the model passed explicitly (`model: sonnet` / `opus`, never left to inherit), by the send-back count: **the first try Sonnet; the second (sent back once) Sonnet again; the third (sent back twice) Opus at high effort**? (No model version number in any rule: the names are configuration.)
- [ ] Is the name `<area>: <task>`, and short (the UI cuts a name at about 14 characters after the area)?
- [ ] **Is the prompt these three lines and nothing else?** (the spawn hook refuses a longer one: `KIT_PROMPT_LINES`, `KIT_PROMPT_CHARS`)
      1. `docs/agents/common-knowledge-and-mistakes.md`
      2. the brief of the agent's type: `docs/agents/builder-brief.md` or `docs/agents/reviewer-brief.md`
      3. the ids of its boxes in `todo.md`
- [ ] Is everything else written where it belongs **before** spawning? What is particular to the task goes **into the todo box**: the user's words, the plan's page, `Lane: <name>`, which object, a measured number, a failure line verbatim, what is settled, files another agent holds. What holds for the next agent of this kind goes into its type's brief, common-knowledge or the area's knowledge. **Committed and pushed first**: a lane starts from main and never sees an uncommitted note.
- [ ] Are the builder slots filled whenever a buildable box is left, the box that others wait for first?
- [ ] **Can the user and you talk to it?** A builder is a plain agent (`Agent`), which takes messages at its next step, never one inside a workflow, which takes none until it ends. One after the other: a builder; one reviewer who plays and looks; the findings go back to the builder with `SendMessage`. A workflow only for reading and paper work of a few minutes.
- [ ] Do only the builder and the mend run a package's tests, and only the merge the whole suite and the replays?
- [ ] Does a big box go in steps that merge by themselves, so that main moves every few hours and branches stay small?
- [ ] Does the box say what to build and in what order (cheapest first; the smallest version that works before any measuring of the old way), with no clock deadline?
- [ ] Is this not the DCC (Blender) session, if the project has one (which gets no agents)?
- [ ] Is it worth an agent rather than the `runner`: does it need to write code? (A list of checks, shots and tests goes to the runner.)
- [ ] Is the ticket one task (or one tight group by cause), from this week's section, with its box id named?
- [ ] Is it worth an agent (more than a handful of tool calls or a known lookup)?
- [ ] Is nobody else (an agent, another session) working in those files right now, or is the split noted in both todo boxes?
- [ ] If it changes code in parallel with another builder, does it run in a worktree (`isolation: worktree`)?
- [ ] If the ticket has several parts, does it say whether to report after each or at the end (the wrap-up hook fires at every stop)? If it is a send-back, does it give the measured number (the gap in metres, the bar to hold), not only the picture's reading?
- [ ] Do common-knowledge or the area's knowledge say where the results go (pictures: path, 1280 JPG q78, names; the notes file; what not to commit)? If not, write it there first.
- [ ] Is "done" clear from the box (the test that must pass, the picture that must show it)? If a test is failing, is its failure line pasted verbatim into the box (a paraphrase can be read the wrong way round), and was the class already red on main?
- [ ] Is every path, worktree and doc the box names real (`git worktree list`, `ls docs/agents`), or does it say to create it? Does it name the commit a camera spot or coordinate was measured on?
- [ ] Have you logged its name and task in the chat (a table if several), so the user can see who does what?
- [ ] Is it a follow-up on an existing agent's work? If so, is it sent to that agent with `SendMessage`, not a fresh one?
- [ ] Have you checked the box isn't already fixed, all of these, over all history? `git log --grep` on the box id and on its section; `git log -i --grep` on the object's name; the report ids in `docs/human-review/`; the report ids in the code (`git grep`: fixes cite the report they answer); `todo.md` for the box's subject (a later section may hold the same bug, fixed). A miss isn't proof: read the box's earlier notes.
- [ ] Is the machine able to carry it (the heavy lock's waiters, free memory and disk for one more `target/`)?
- [ ] **Is the box itself fit to hand out?** The user's words quoted and the main session's guess marked "unverified"; each report in it with its own status; duplicates linked; every file it lists exists; a picture it cites says how it was taken; a play check names its route and preconditions; and whether it needs an unmerged branch.
- [ ] Is its lane made with `bash tools/process/lane.sh start NAME --in DIR`, so that its first build doesn't compile every outside crate again?
- [ ] Does `python tools/process/worktrees.py` pass (`KIT_MAX_WORKTREES`, `KIT_MIN_FREE_GB`)?
- [ ] A player or tester agent (one that plays the game through a bot interface): did the user ask for it?
