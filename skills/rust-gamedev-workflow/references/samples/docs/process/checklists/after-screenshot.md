# After screenshot

- [ ] Are pictures read **one per image**, never tiled into a contact sheet? A sheet of sixteen hid a model that was inside out.

- [ ] Has the world been rebuilt since the report? If so, is the subject still at the report's spot in today's world (checked in the loaded state: by its id, a ray, the terrain's material) before the shot is taken, with the new spot noted if it moved? (A rebuild can move a feature: an "after" shot of an empty place proves nothing.)
- [ ] Is it the **same camera, time, seed, quality tier, settle count and size** as the before (or does the note say why not and what the new spot is)?
- [ ] Is it the game's own headless render (`shot.py`, with `--pair` for the two), never computer-use or a whole-screen capture?
- [ ] Do both come from the same adapter (the sidecar .json names it)?
- [ ] Were there enough settle frames for exposure, probes and temporal effects (a view that looks half-converged re-shot before calling it a change)?
- [ ] Have you **read it yourself** at full size, and is the fix visible?
- [ ] Is nothing new wrong in it (the subject hidden, floating, inside something, black, magenta)?
- [ ] A creature or a person: is it **solid**, its near side in front of its far side? Enlarge its face and wherever something sits on it: both of a rider's legs showing, or a hollow face, means the model is inside out. `tools/blender/check_inside_out.py` settles it.
- [ ] If the fix isn't visible: has it gone back in the queue, not just been noted?
- [ ] Does the note say in one or two lines what the picture shows and whether the fix took (*Claude: ...*)?
- [ ] For a world change: are the before and after overview images (the map or snapshot your project makes) there too?
- [ ] Is it saved as `docs/human-review/<date>/<box>-after.jpg` (1280 wide, JPG q78), with the pair added to today's file under the task's section?
- [ ] For a fix about one thing passing through another (a pole, a chair, a wheel, a hand), have you **cropped the contact point, enlarged it about three times** and read that, before ticking? At full frame a 5 cm crossing is a few pixels.
