# Merge (the main session, after an agent reports)

- [ ] Have you read the diff?
- [ ] Have you read the agent's generated-index diff (in its report, or `git diff main...<branch> -- docs/generated`): is every new script and tool there with a purpose line, and nothing gone that should stay?
- [ ] Have its tests run and passed, and `check.sh` on the merged tree?
- [ ] Did its test list cover **every test that reads what it changed** (grep the tests for the types it touched, and run the ones it missed)?
- [ ] After the merge: are the generated indexes remade on main (`python tools/index/generate-onboarding.py`) and committed, so the next branch's diff shows only its own work?
- [ ] Is it merged to main, and its worktree and branch removed (only once its HEAD is in main and nothing is uncommitted)?
- [ ] Did it change the simulation? If so, does `replay.py` agree, or was the new hash blessed on purpose? The world or a generator? If so, have you gone down [Main rebuild](main-rebuild.md)?
- [ ] Is there a before/after pair for the task in today's human-review file, **read by you first**?
- [ ] Is a pair that's not visible or wrong sent back to its author (the second try on the same model, the third on the top model at high effort), not just noted?
- [ ] For a world change: are the before and after overview images in the review?
- [ ] Is the todo box ticked with a one-line note (commit ids, where the pictures are), and only once the after shows it?
- [ ] If it can't be ticked yet: is the box **noted at the merge** ("built, merged <commit>; owed: <the picture or play check>"), committed and pushed, so nobody hands it out again?
- [ ] Have failures gone back to their author straight away, grouped by cause?
- [ ] Were files that every branch edits (text tables, registries) merged by key, with deletions kept, not by hand?
- [ ] Is every new source file in the merge reached from a `mod` line, and every new asset committed?
- [ ] If two branches changed the save format or a shared registry, does one test load an old save and list both entries?
- [ ] Where there's nothing to see, does the human-review section name the test instead?
- [ ] If a bug got through to the user, was its view added to the picture-review `views.json`?
