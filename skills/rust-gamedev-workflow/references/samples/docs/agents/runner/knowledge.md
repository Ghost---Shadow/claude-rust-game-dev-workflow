*Sample from the rust-gamedev-workflow kit: adapt to your project.*

# runner: checks, shots and tests on request (a case study)

*Shared rules: `../builder-brief.md` and `../common-knowledge-and-mistakes.md`. This is a knowledge file, kept as an example of what a good one holds: where things live, how it works, what is not built, the onboarding critique, and later lessons added by the next agents. The numbers and names are placeholders for yours.*

## Where things live
- `tools/engine/check.sh`, `tests.py`, `shot.py`, `replay.py`, `perf.py`; `.claude/agents/runner.md` (the small-model agent that runs a list of them).
- Named views: `tools/engine/views.json`; the review tier's: `tools/engine/review/views.json`.

## How it works
- The game draws headless: `shot.py` starts the game's `shot` command, which renders N settle frames and writes the PNG; a `.json` beside it says which commit, camera, save and adapter.
- Everything heavy goes through `tools/heavy.sh`, so two requests never build at once.

## Real runs
- <date> <what was run> <how long it took> <what it showed>. Keep the few that tell the next agent what to expect.

## Not built
- <what was designed and dropped, and why>.

## Onboarding critique
- <what cost time: what was looked for, where it was expected, where it was>.

## Aiming review "after" pictures (a later agent's lessons)
- **Aim as the game's camera does**: a pivot at head height over the player's feet, the camera some metres back along yaw and pitch, looking at the pivot: `cam = pivot - back * (cos p sin y, -sin p, cos p cos y)`. The subject then sits mid-frame. A fixed pitch from a fixed distance missed about a third of the views.
- **Yaw can come off the before-picture's compass strip** if the HUD has one: read the strip's letters against the screen centre and convert pixels to degrees. A bug report that gives no camera heading is not "yaw 0" (that aims one fixed way). **Pitch from the horizon**: rows above the centre over the half-height, times tan(fov/2), atan. Know the camera's field of view.
- **A camera that only checks the ground under it** can still sit inside a shelf or a wall: keep the camera near, or check what is between the pivot and the camera.
- **A dark setting can render black.** Pick a time or a light state in which the subject is lit, and use the same for before and after.
- **Run-time-only things:** keep a list of what exists only after some play (with the save or replay that gets there) before promising a picture.
