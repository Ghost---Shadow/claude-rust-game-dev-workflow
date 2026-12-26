# Session start

- [ ] Have you read CLAUDE.md, the coordinator's index (`docs/process/coordinator/README.md`, shown by the hook), this folder's README and the week's todo section?
- [ ] Have you run `git status` and know what's uncommitted and whose (other sessions may share the checkout, so you stage only your own paths)?
- [ ] Have you read usage and know the stop line (the user's, default **90% of the 5-hour limit or 95% weekly**)?
- [ ] Does the project build and check where you are (`bash tools/engine/check.sh`), and on a new machine or a cloud session, is the toolchain there (cargo, the targets, a GPU or software adapter)?
- [ ] Is the user not playing the game (no game process running without its agent flag)? If they are: are you holding back builds and heavy jobs?
- [ ] Have you listed the running agents and worktrees, and removed the merged worktrees (`python tools/process/worktrees.py`)?
- [ ] Is the branch you commit on the right one (`main`, or the branch this session was told to use, `KIT_MAIN_BRANCH`)?
- [ ] **Never stop:** when a job ends, do you start the next, and on a question with a sensible default, do you say the default and act?
- [ ] After a reboot or crash: is `.git/refs/heads/main` not NUL bytes, and are the files written just before it whole?
- [ ] Is usage re-read after each agent reports and between boxes, not only now?
- [ ] Does your closing message list what you assumed, with no "needs you" section and no closing question?
