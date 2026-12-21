# B-roll source boundary

This implementation was designed after inspecting [`pyang5166/gbro-collage-broll`](https://github.com/pyang5166/gbro-collage-broll) at commit `a1a4ee2e2abf7d44e460026b706d0c72c2cf8a91` (2026-07-15). The upstream repository is MIT licensed.

The physical-contact and material-provenance refinements were also informed by [`MiniMax-AI/MiniMax-H3/skills/paper-collage-explainer-generator`](https://github.com/MiniMax-AI/MiniMax-H3/blob/d21241f0a4b3acbb34c97dae47fa417b7065e438/skills/paper-collage-explainer-generator/SKILL.md) at commit `d21241f0a4b3acbb34c97dae47fa417b7065e438`. That repository points to the MiniMax H3 Community License rather than an MIT-style root license. This Skill therefore records only independently expressed workflow mechanisms; it does not copy upstream prompt prose, examples, or code. This is a provenance boundary, not legal advice.

## Mechanisms absorbed

- Compress one short spoken line into one readable visual metaphor instead of illustrating every word.
- Use three explicit gates: metaphor approval, still approval, then video generation and temporal QA.
- Let approved items advance independently in a batch so rejected items do not block or trigger spend for the rest.
- Prefer 3–6 separable paper groups, a flat color field, tactile assembly from empty, and an approved completed still as the last-frame contract.
- Judge the motion path and the last-frame match, not only a representative thumbnail.
- Record the actual first frame, temporal contact sheet, actual last frame, approved-still comparison, and exactly one item-bound human terminal decision as delivery evidence rather than relying on an accepted status alone; live-probe still frame count and video media properties.
- Make each group enter, contact, micro-rebound at most once, press flat, settle, and lock before the next group moves.
- Replay both pack and registered-theme negative rules in the video prompt. Permit aging or newsprint only when the selected theme and approved still declare it; reject accidental kraft, yellowing, dirt, stains, or heavy wrinkles.

## What was not copied

- No upstream API, upload, environment setup, or video-generation script is bundled.
- No default credential path, shared virtual environment, provider preview identifier, or automatic paid call was adopted.
- The current Skill keeps its existing `manual-guided` boundary: it creates prompts, job manifests and QA checklists; the user operates the generation UI or explicitly chooses another authorized execution route.
- The original repository's specific wording, examples and directory layout are not treated as universal requirements.
- The MiniMax skill's sound-effect defaults were not adopted: reusable B-roll remains silent so the parent edit controls narration, music, and SFX.

## Merge decision

This is a `merge`, not a new sibling Skill. Full explainers and short B-roll share the Vox editorial core, style locks, asset rights rules, media ingest expectations and QA vocabulary. The B-roll route is a smaller artifact mode inside the existing Skill and must not force the three-clip explainer schema on a five-second insert.
