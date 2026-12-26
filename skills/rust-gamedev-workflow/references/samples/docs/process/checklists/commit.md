# Commit (anyone)

- [ ] Did you run `git status` first?
- [ ] Are you staging exact paths only (no `git add -A`, no `commit -a`)?
- [ ] Is nothing from the never-commit list staged (IDE files, `target/`, pictures and logs, the user's own notes file, any generated file the project names)?
- [ ] Are there no secrets and no LFS, and is any file near the host's size limit split or generated rather than LFS'd?
- [ ] Does every outside texture or sound have its ledger row (source, licence, date, SHA-256)?
- [ ] Does the message end with the Co-Authored-By line?
- [ ] Will you **push** straight after?
- [ ] Is `todo-later.md` left unstaged, unless `git status` showed it clean before your own change?
- [ ] Is every script you commit reusable (under `tools/`, takes arguments, no machine paths), with one-off patches left in the scratchpad?
- [ ] Does each new tool under `tools/` have its line where the onboarding index lists tools? Without one nobody finds it.
- [ ] Does each new source file start with a `//!` or `// Purpose:` line (at most 140 characters), and is it reached from a `mod` line?
- [ ] Did `bash tools/engine/check.sh` end `CHECK OK` (format, check, clippy with warnings denied, extra targets, sim lint)?
- [ ] Do the tests of what you touched pass (`python tools/engine/tests.py`), and `replay.py` if the simulation changed (a new hash blessed only if the change was meant)?
- [ ] In the main checkout, is a tracked file (todo.md above all) **edited inside the same locked script that commits it**, never left edited while waiting for the lock? Another session's branch switch or merge would take it along.
- [ ] Is a script that writes notes holding backticks written with a **quoted** heredoc (`<<'EOF'`)? Unquoted, the shell runs each backticked word and drops it from the note.
- [ ] Is HEAD on `main` (or the session's working branch), not detached or on an agent's branch? In a shared checkout, commit with `tools/process/commit_on_main.sh "message" path...`: it takes the heavy lock first, so no other locked job can switch branches between your check and your commit.
- [ ] Is each outside texture, sound or model also credited where the project lists credits?
- [ ] A change to the kit (this workflow's own repo): is it made there, not here, with a grep for the user's name, email and keys before pushing a public repo?
