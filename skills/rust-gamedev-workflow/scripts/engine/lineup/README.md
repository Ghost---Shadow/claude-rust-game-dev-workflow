# The lineup scene: a contract

A lineup is one scene that puts **every model, every material and every machine state on its own pad**, so that a change to
a mesh, a shader or a state machine can be looked at in one picture instead of hunting for it in the game. The kit does not
draw it (your engine does); it says what yours has to offer so that `tools/engine/shot.py` can photograph it.

## What the game's shot command provides

- Views named `lineup-<what>`, taken with `shot.py --view lineup-<what>`: at least `lineup-models`, `lineup-materials`
  and `lineup-machines`; `lineup-<name>` for one subject close up.
- **Every entry comes from the game's own registry** (the list of models, materials, machine states), never from a
  hand-written second list: a new one appears on a pad without anyone adding it.
- Pads in a grid, spaced so that no subject hides or shadows another; each pad labelled with the subject's id when the
  HUD is on (`--hud`), and a 1.75 m figure or a metre grid for scale.
- Machine states side by side: idle, working, jammed, broken, each frozen at a chosen moment of its animation.
- A wireframe option (`lineup-<what>-wire`), to see holes, doubled faces, inside-out faces and triangle density.
- Fixed light, fixed camera, fixed clock and seed: two runs of the same commit give the same picture, so that a
  before/after pair differs only where the change is.
- For materials: the same test shapes (sphere, flat plate, bent edge) for each, lit from the game's own environment, with
  a row from new to worn. A metal that looks right only on the sphere is not right.

## When to shoot it

After a change to a mesh, material, shader or machine state, and as a group of the picture-review tier
(`tools/engine/review/views.json`). Keep the view names stable: runs are compared by name.
