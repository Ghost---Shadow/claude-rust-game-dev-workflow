# Build and run work (anyone)

- [ ] Do the [rules for every agent](../../agents/common-knowledge-and-mistakes.md#rules-for-every-agent) hold (no direct control, headless only, the copy of the saves, one heavy job at a time)?
- [ ] Is each claim about the game backed by something you ran: a build, a test, a replay or a picture?
- [ ] Is every release build, full test run, bake, bench and package under `bash tools/heavy.sh`, with a timeout?
- [ ] Did you read the tool's last line (`CHECK OK`, `TESTS OK`, `SHOT`, `PERF OK`), not only the exit code?
- [ ] Is a solo look or check done with `shot.py`, `replay.py` or a bot run, never a window on the user's screen?
- [ ] Is what you built or ran of the commit you mean (your branch's worktree, not a stale binary from another one)?
- [ ] Are numbers compared only from the same machine, adapter and build profile (a software rasteriser's timings mean nothing)?
- [ ] After a package: does `dist/` hold the newest build only, with the older ones deleted once the new one was checked, and any bug reports beside an old program moved out first?
