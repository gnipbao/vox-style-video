# Papercraft profile source boundary

The optional `papercraft-diorama-stop-motion-v1` production profile was informed by [`MiniMax-AI/MiniMax-H3/skills/papercraft-stop-motion-explainer`](https://github.com/MiniMax-AI/MiniMax-H3/blob/d21241f0a4b3acbb34c97dae47fa417b7065e438/skills/papercraft-stop-motion-explainer/SKILL.md) at commit `d21241f0a4b3acbb34c97dae47fa417b7065e438`.

The MiniMax repository points to the MiniMax H3 Community License. This Skill records independently expressed mechanisms and does not copy upstream prompt wording, examples, UI flows, or generation code. This note records provenance and is not legal advice.

## Mechanisms absorbed

- An explicit four-plane diorama plan: foreground occluder, midground knowledge object, supporting background, and far-background field.
- One declared paper mechanism per clip: hinge, pull-tab, slider, or rotating disc.
- Closed policy tokens for deliberate stepped motion, at most one restrained micro-rebound after contact, then press-flat and settle-lock behavior; active clips serialize motion with `max_simultaneous_actions: 1`.
- Shadows must explain contact and spacing between planes rather than becoming decorative depth noise.
- Paper stock and aging must come from the selected registered theme and accepted style anchor.

## Scope decision

This is an opt-in Full Explainer production profile, not an eleventh theme and not a default for A-roll, B-roll, or C-roll. Activating it requires the exact `PAPERCRAFT_PHYSICS_LOCK`, `canonical-exact-v1` prompt replay, one serialized `paper_mechanism` per clip, and one `depth_plan` per beat. The profile cannot downgrade exact replay; without the profile fields the ordinary schema 1.6 route behaves as before.

## What was not copied

- No upstream choice-card UI, canvas workflow, provider default, model invocation, SFX prescription, or automatic generation loop is bundled.
- No globally enforced diorama look was added; themes continue to own palette, materials, typography, and visual identity.
- No sound-effect default was adopted. Audio remains governed by the existing Full Explainer strategy.
