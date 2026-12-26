*Sample from the rust-gamedev-workflow kit: adapt to your project.*

# What's switched off (template)

Every gameplay feature, mission and mechanic that is in the code but off: where it's switched off, since when, why (the user's reason, in a phrase) and how to bring it back. Keep it up to date when a switch goes on or off.

"Switched off" means the player never meets the feature: no mission offered or on the board, no marker, no prompt, no spawn, no lines. A save that already had it keeps its flags; a mission under way is parked (put away by a `WithdrawWhen`-style rule, back when the switch goes on), not lost.

## 1. The one-class list (`sim/src/switched_off.rs`)

One module, `switched_off`, holds these, a `pub const bool` each (true = off). **To switch one back on, set it to `false`**, delete its row here, and drop its case from the test that pins them. One test (`as_shipped_every_switch_is_off`) pins every switch as shipped, so no switch changes by accident; one test per switch checks what it hides. A test of a switched-off feature passes the switch in as a parameter, so the feature's own older tests keep running.

Why one class: a flag scattered across ten files is lost; one list can be read, pinned and reviewed at once.

| Switch | What's off | Where it's read | The reason |
|---|---|---|---|
| `FEATURE_A` (invented) | The feature's spawns, its mission and its fees; the building that hosts it still goes up. | `sim/src/feature_a.rs` (`off`, `tick`), `sim/src/missions.rs` (its mission) | "disable until further notice; it is already implemented" |
| `FEATURE_B` (invented) | Every placed instance of the decoration; its audio lines stay. | `sim/src/feature_b.rs` (`wanted`) | "it is ruining the mood" |
| `FEATURE_C` (invented) | The area isn't placed, its mission is never offered (a save that finished it keeps it finished, so it isn't paid twice later); the debug command says it's off. | `sim/src/feature_c.rs` (`new`) | "disable until further notice" |

## 2. Switches that live elsewhere

Older or local switches, one row each: where, since when (date, commit), the reason and how to bring it back.

| What's off | Where | Since | Reason | Bring it back |
|---|---|---|---|---|
| An optional co-op extra | `net/src/extra_share.rs`: `const PARKED: bool = true` | <date> | "park it for now" | `PARKED = false` |
| One collectible | `sim/src/finds.rs`: `off: true` on that entry | <date> | "makes no sense, disable it" | delete `off: true` |

Minor, looks only: a held prop, a model switch. One line each with file and flag.

## 3. Tests switched off

- Which test groups are skipped, where, why (memory, disk, time) and how to run them (`cargo test -- --ignored`, or the environment variable that turns them on).
- Tests ignored with a feature (name the feature's row above).

## Not switched off, though it looks it

Flags that read like switches but are on, or are test and dev hooks (flags that tests turn off, instant-mode and auto-play dev hooks). List them so nobody "fixes" them.
