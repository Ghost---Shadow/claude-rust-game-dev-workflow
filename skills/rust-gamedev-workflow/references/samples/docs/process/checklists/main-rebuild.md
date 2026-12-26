# Main rebuild (the main session: a rebake or regeneration of the world and assets)

- [ ] Does it change only the delta (no re-baking of unchanged assets, no rewriting identical ones), and is it you, the main session, running it, under `tools/heavy.sh`?
- [ ] Before: is `git status` clean of your paths, so the rebuild's diff is only its own?
- [ ] After: does the game load it (a shot of the default view), and do old saves and replays still load?
- [ ] Does your project's landmark check pass (the things that must exist: the count of each kind of site, machine, door, spawn)?
- [ ] Where the world changed: is there a snapshot of it?
- [ ] Has the picture review run (`tools/engine/review/run.py`, the picture-reviewer writes the report)?
- [ ] Is every WRONG in it marked FIXED or ACCEPTED with the reason (the pre-commit gate checks)?
- [ ] Have you read the LOOK verdicts' pictures at full size?
- [ ] Have views that may not have converged been re-shot before you treat a change as real?
- [ ] Is the rebuild's diff only the delta (a second rebuild changes nothing), with any churn fixed at its source rather than left out of the commit?
- [ ] Is no builder or runner in the middle of a run in this checkout before you start?
- [ ] After a merge: was the binary that rebuilds **built from the merged code** (check its commit), not an older one left in `target/`?
