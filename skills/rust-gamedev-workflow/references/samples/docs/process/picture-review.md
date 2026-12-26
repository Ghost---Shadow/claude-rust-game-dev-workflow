*Sample from the rust-gamedev-workflow kit: adapt to your project.*

# The picture-review tier

A test tier between the code tests and the user's playtests: fixed views of the world are pictured by the game's own headless renderer, and a cheap-model agent (`.claude/agents/picture-reviewer.md`, sample: references/samples/claude/picture-reviewer.md) reads every picture for what looks wrong or out of place, comparing each with the last run's picture of the same view. Code tests only check that something is there; this tier checks that the world still looks right after a change.

## The pieces

- **`tools/engine/review/views.json`**: the fixed views, in groups. Each group has a `look_for` line saying what can go wrong in that kind of view. Each view has a stable `name` (runs are compared by it), a camera (`x,y,z,yaw,pitch[,fov]`, or a named view), a time of day and a save or state where it needs one. A good first group is an aerial: each important area from straight above, north up.
- **`tools/engine/review/run.py`**: `run.py [group...]` shoots the views with `shot.py`, one at a time, and writes `runs/<stamp>.collected.json`, pairing each picture with the previous run's picture of the same view; a view that failed or came out blank says why. The runs folder isn't committed.
- **The picture-reviewer agent**: reads the collected file, opens every picture at full size, gives each view OK, LOOK or WRONG, and writes `docs/test-runs/picture-review/<stamp>.md`.

## The same picture every time

Every view is a headless shot with a fixed seed, time, camera, quality tier and settle count: quick, no window, and the same every run. What exists only after some play (a filled shelf, a running machine) is reviewed from a saved state or a replay, not by playing by hand.

## Stills that lie

- **Too few settle frames.** Temporal effects, exposure and probes have not converged: dark interiors, noise, missing bounce light. Give the view its settle frames.
- **Another adapter is another picture.** A software rasteriser and a GPU differ in filtering and precision; compare runs of the same adapter (the sidecar names it).
- **Before calling something missing or floating, shoot it again alone,** and look at the last run's picture of the same view.

## When it runs (the coordinator)

- After every change to the renderer, the materials, the assets or the world's layout, and before a playtest build.
- `python tools/engine/review/run.py` (the coordinator or the `runner`), then the picture-reviewer agent. Name the agents by area and task, for example `picture-review: Read run <stamp>`.
- A WRONG verdict becomes a todo box under the current playtest's section, with the picture, and goes to the area's agent; LOOK verdicts are read by the coordinator at full size before they're dismissed or boxed.

## Adding views

Add a group to `views.json` with its `look_for`, or views to an existing group. A good view is one that has gone wrong before (a playtest note) or shows many systems at once.
