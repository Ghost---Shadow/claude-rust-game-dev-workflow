*Sample from the rust-gamedev-workflow kit: adapt to your project.*

# Slow tests: what could run on a smaller world (template)

A plan, not a change. Tests that build the whole world pay its build time every time, and on a big project that is most of the full run. This doc lists which tests could run on a smaller world instead, and what each move saves. Keep one per project; update it when a move is made or refused.

## Method

1. **Find the candidates.** Every test that builds the whole world or loads every asset: read it off `tools/index/code_index.py` and the latest run's times (`tools/engine/test_times_html.py`; a test never timed counts its file's mean).
2. **What a move saves** is the world's build, not the test's own work: (whole-world build) minus (small-world build). Measure both once; a test that runs for minutes saves the same few seconds as a quick one.
3. **What each test reaches** is read from its file: its setup, its names and bodies where the name doesn't say, and which systems it starts. Where the call isn't clear, the note says "worth a look".
4. **Try an existing small world before a new one.** A new one (the whole world's layout with one area kept) is only needed where a test looks at the terrain or a building itself.
5. **Prerequisite first:** anything that starts only for "the real world" needs one shared check, so it also starts in the small ones.
6. **A statics check.** Tests may share a process; any process-wide static that remembers a world must be reset or keyed. After moving a test, run it once alone and once with its file.
7. **Every test that stays gets its reason on its line** (a comment), so the next pass doesn't move it back.

## Columns

- **Saved (min):** tests moved times the per-test saving, never more than the file's minutes on the whole world.
- **Effort:** S a line or two, M a setup change or a new small world, L a rewrite.
- **Risk:** how likely the test passes on the small world for nothing, or fails for a reason that isn't the game's (low, medium, high).

## Not worth moving

- Tests that share one built world (one build each, a few seconds at most).
- Tests where the world is the subject (placement, rendering, far levels of detail, whole-map checks).
- Load-time tests and start-up tests.
- A multi-step flow played end to end (the whole chain is the point).

## The table, by minutes saved

| Tests | Whole-world tests (minutes) | What they need | Target | Saved (min) | Effort | Risk | Note |
|---|---|---|---|---|---|---|---|
| `counter_*` (invented) | 14 (2.1 min) | one counter, its ledger; no terrain | small world, 13 tests | 1.0 | S | low | Keep the one that checks the placement against the world. |
| `site_build_*` (invented) | 21 (3.8 min) | one site built at run time, and the road to it | new "site" world, 19 tests | 1.4 | M | medium | Needs the site's rectangle kept whole. |
| `world_layout_*` (invented) | 9 (1.2 min) | every site's footprint | stays | 0 | - | - | The world is the subject. |

## Totals

Write the sum at the top once the table is filled: minutes saved of the full run, and how many come from moves that need no new world (do those first).
