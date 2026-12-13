# Action cheat-sheet (the bundled Quaternius rig)

These are the exact action names in `assets/quaternius/UAL1_Standard.glb` + `UAL2_Standard.glb` (both load onto the
same skeleton). Pass them to `dummy.clip(name, start, end, ...)`. `gk.actions()` lists them from inside Blender.
Lengths are in frames at 24 fps; `_Loop` actions cycle cleanly (clip() repeats them to fill the range).

Scale note: a walk or jog covers ground in proportion to the dummy's size. A 3.8 m giant (`height=3.8`) walking
`Walk_Loop` strides about twice as far per cycle as a 1.8 m dummy, so key his `move()` path to match.

| Group | Actions (frames) | Notes |
|---|---|---|
| Idle / stand | `Idle_Loop` (60), `Idle_FoldArms_Loop` (60), `Idle_No_Loop` (60, head shake), `Yes` (60, nod), `Idle_Talking_Loop` (70), `Idle_TalkingPhone_Loop` (70), `Idle_Rail_Loop` (60), `Idle_Rail_Call` (60), `Idle_Lantern_Loop` (60), `Idle_Torch_Loop` (30), `Idle_Shield_Loop` (60) | Layer `Idle_Talking_Loop` over `Idle_Loop` with `influence` for a speaker |
| Walk | `Walk_Loop` (32), `Walk_Formal_Loop` (32), `Walk_Carry_Loop` (48, arms out holding something), `Zombie_Walk_Fwd_Loop` (32) | Root stays put: move the dummy with `move()` |
| Run / move | `Jog_Fwd_Loop` (22), `Sprint_Loop` (16), `Crouch_Fwd_Loop` (48), `Crouch_Idle_Loop` (70), `Slide_Start` (20) / `Slide_Loop` (48) / `Slide_Exit` (12), `Roll` (35), `Swim_Idle_Loop` (80), `Swim_Fwd_Loop` (32) | |
| Jump / climb | `Jump_Start` (32), `Jump_Loop` (60), `Jump_Land` (30), `NinjaJump_Start` (23), `NinjaJump_Idle_Loop` (48), `NinjaJump_Land` (30), `ClimbUp_1m` (16) | |
| Sit | `Sitting_Enter` (31), `Sitting_Idle_Loop` (40), `Sitting_Talking_Loop` (70), `Sitting_Exit` (24), `Driving_Loop` (40) | Seat height comes from `gk.chair_for()` |
| Reach / pick up / use | `PickUp_Table` (20, both hands forward at waist height), `Interact` (48, reaches one hand forward: press, point, touch), `Chest_Open` (32, bends right down to open something on the floor), `Consume` (32, hand to mouth), `Push_Loop` (64), `Fixing_Kneeling` (124), `Farm_PlantSeed` (66), `Farm_Watering` (91), `Farm_Harvest` (60), `TreeChopping_Loop` (23) | For an exact grab use `ik()` + `carry()` instead |
| Throw / shoot / cast | `OverhandThrow` (32), `Pistol_Idle_Loop` (40), `Pistol_Aim_Neutral` / `_Up` / `_Down` (4), `Pistol_Shoot` (15), `Pistol_Reload` (40), `Spell_Simple_Enter` (12), `Spell_Simple_Idle_Loop` (50), `Spell_Simple_Shoot` (12), `Spell_Simple_Exit` (10) | |
| Fight | `Punch_Jab` (20), `Punch_Cross` (24), `Melee_Hook` (11) + `Melee_Hook_Rec` (14), `Sword_Idle` (40), `Sword_Attack` (36), `Sword_Regular_A` / `_B` / `_C` (+ `_Rec`), `Sword_Regular_Combo` (72), `Sword_Heavy_Combo` (104), `Sword_Block` (29), `Sword_Dash` (37), `Shield_OneShot` (20), `Shield_Dash` (26), `Idle_Shield_Break` (25) | |
| Hit / fall | `Hit_Chest` (8, a flinch: he stays on his feet), `Hit_Head` (10, head snaps back), `Hit_Knockback` (20, **knocked flat**: he ends on the ground), `Death01` (57, collapses), `LayToIdle` (36, gets up from lying) | Pick `Hit_Chest` for a reaction; `Hit_Knockback` only when he really goes down |
| Big gestures ("roar", threat, joy) | `Zombie_Scratch` (43, crouched claw), `Spell_Simple_Shoot` (one arm thrust out and up), `Zombie_Idle_Loop` (32, hunched sway), `Punch_Cross`, `Dance_Loop` (24), `Idle_Shield_Break` | No real roar: slow one of these down (`speed=0.6`) and add a `look()` up. Check the pose in a still first |
| Pose only | `A_TPose` (60) | Rest pose; don't animate with it |

Bones you'll aim at or parent to: `pelvis`, `spine_01`-`spine_03` (chest), `neck_01`, `Head`, `clavicle_*`,
`upperarm_*`, `lowerarm_*` (the IK bone), `hand_*`, `thigh_*`, `calf_*`, `foot_*`, `ball_*` (`_l` / `_r`; at yaw 0 his
right side is at world -X).
