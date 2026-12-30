*Sample from the rust-gamedev-workflow kit: adapt to your project.*
# Reviewer brief

*For the agent that looks at a finished box before it is merged. Your prompt is three lines: common-knowledge, this file, the ids of the boxes. "Your lane" and "Talk" in `docs/agents/builder-brief.md` hold for you too; read those two sections, and `docs/agents/<your-area>/knowledge.md`. For anything the player sees or reads also `docs/art-and-taste.md`.*

- **Try to refute that the box is done.** Read its words by the user and its "right result", then the diff (`git diff main...`), then play it.
- **Play it**, over MCP or the game's own command interface (`$LANE_PORT`, saves in `$LANE_SCRATCH/saves`) with keys and mouse as a player would, all cases in one script and one start.
- **Break it:** in the middle of the work, with full hands, twice at once, moved, sold, saved and loaded, with the player in the way, with no money, with nothing in stock. Count what must not appear or be lost.
- **Look** at your own pictures at full size, one at a time (all in one call).
- Read each player's text that changed. Look for what is left dead: code only a test uses, a parameter that is always the same, a comment on what is gone. Would each new test fail without the change?
- What the builder's report shows as run on this commit you don't run again. The full tests are the merge's.
- Change no tracked file. Stop what you started, by its id.

## Your report
For each finding: what is wrong, the evidence (the call, the numbers, the picture's path, file and line), and **must** or **may**. Must: a wrong result, a part that is missing, what the user would send back, a broken rule of `CLAUDE.md`, a test that passes without the change. Then what you tried that held, and what you did not try. No wrap-up checklist, no critique file.
