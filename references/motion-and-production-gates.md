# Motion contract and production gates

Use this contract for schema 1.5/1.6 full explainers. It turns animation from a mood description into a replayable sequence that can be checked before any paid storyboard or video generation.

## Animation unit

Each clip owns one `motion_contract`:

- `opening_state`: the approved composition visible at the start
- `closing_state`: the approved bridge or final composition
- `camera_policy`: `locked-overhead`, `restrained-parallax`, `single-axis-push`, or `static`
- `transition_out`: `stable-bridge`, `editorial-cut`, `paper-wipe`, or `clean-close`
- `closing_hold_seconds`: 0.5–3 seconds, while leaving at least 0.5 seconds for the final beat's action
- `max_simultaneous_actions`: one by default; two only when both actions express one relationship
- `forbidden_motion`: at least three named failure modes

Each beat owns one `motion` object with this exact semantic sequence:

1. `layer_group` identifies the only group being animated.
2. `entry` describes how that group appears without resetting the whole scene.
3. `action` performs one evidence-bearing change.
4. `settle` creates a readable pause before the next group.
5. `energy` is `low`, `medium`, `high`, or `key-reveal`.

The storyboard frame describes the target composition. The motion object describes how the composition is constructed. Do not substitute a generic zoom, float, dissolve, camera orbit, or full-frame fade-in for that construction.

## Timing rules

- Animate one visible action at a time.
- Enter → act → settle before the next layer group begins.
- Use the largest change only for the key phrase or reveal.
- Do not invent objects absent from the approved storyboard or declared assets.
- Preserve the final composition without new motion for `closing_hold_seconds`.
- A bridge must be a usable opening state for the next clip, not merely a visually similar frame.

Generate full-explainer video prompts from the manifest instead of hand-copying the contract:

```bash
python3 scripts/scaffold_video_prompts.py /absolute/path/to/project.json
```

Every generated prompt contains `MOTION_CONTRACT_LOCK:vox-paper-motion-v1` plus the opening, closing, camera, forbidden-motion, and per-beat entry/action/settle clauses. Use `--overwrite` only after an intentional manifest change.

## Director-plan replay

When `production_gate.director_contract_required` is true, the plan must contain:

- `director.contract_version: vox-director-plan-v1`
- one declared arc plus a non-empty selection reason
- one hook type and one ending
- `director.coverage_policy: at-least-two-framing-types-per-clip`
- `director.camera_variation_policy: not-all-clips-identical`
- one `framing` value (`system-wide`, `subject`, or `detail`) on every beat

Use at least two framing values per clip and at least two allowed camera policies across multiple clips. If repetition is an intentional explanatory choice, record `coverage_exception` on the clip or `camera_variation_exception` on the director object. Generated storyboard and video prompts must repeat `DIRECTOR_PLAN_LOCK:vox-director-plan-v1`, the selection fields, and the applicable beat framing.

## Optional papercraft physics profile

Activate this profile only by setting both:

```json
{
  "craft_profile_id": "papercraft-diorama-stop-motion-v1",
  "craft_prompt_signature": "PAPERCRAFT_PHYSICS_LOCK:papercraft-diorama-stop-motion-v1"
}
```

Then every clip requires one `paper_mechanism` with a hinge, pull-tab, slider, or rotating disc, and `motion_contract.max_simultaneous_actions` must equal `1`; every beat requires a `depth_plan` that names its foreground occluder, midground knowledge object, background support, far-background field, and shadow interaction. The physics fields are exact policy tokens—`deliberate-stepped-increments`, `at-most-one-restrained-after-contact`, and `press-flat-settle-before-next-action`—so contradictory free prose cannot override the stepped move → brief contact → restrained micro-rebound → press-flat → settle-lock sequence.

The selected registered theme and accepted storyboard remain the only material source. Preserve declared aged/newsprint treatment when present; reject unapproved kraft substitution, yellowing, dirt, stains, heavy wrinkles, or generic distressed texture. The profile remains opt-in and does not alter the ten-theme registry.

## Production gates

The gate inspector emits both JSON and Markdown evidence under `handoff/`. A gate either returns `PASS` or exits nonzero with `BLOCKED` and named blockers.

### Plan gate

```bash
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate plan
```

Requires a valid schema 1.5 or 1.6 manifest with no unresolved template placeholders. An active director or papercraft contract must be structurally complete here. This gate is suitable for creative and budget approval; it does not authorize generation.

### Storyboard-generation gate

```bash
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate storyboard-generation
```

Requires approved storyboard tasks, all prompt and handoff files, download folders, intact style locks, rights confirmation for declared assets, and a visible positive storyboard cost in the manifest.

### Video-generation gate

```bash
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate video-generation
```

Requires accepted storyboard frames and ingest evidence, approved clips, visible positive storyboard and video costs, all video prompts, one exact narration section, one exact per-beat approved-text ledger, and exact replay of the manifest's motion fragments plus every active director or papercraft fragment. New manifests use `production_gate.prompt_replay_mode: canonical-exact-v1`, so each storyboard/video prompt must equal the deterministic scaffold byte for byte; update the manifest and regenerate instead of hand-editing. A correct line does not excuse a second stale, Markdown-wrapped, or conflicting instruction. Director and papercraft activation requires exact mode; only older ordinary manifests without either new contract may retain the structural replay path.

### Assembly gate

```bash
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate assembly
```

Requires accepted generated clips, clip ingest evidence, media files, and the complete upstream gate contract.

## PASS does and does not mean

`PASS` proves deterministic readiness: schema, paths, files, signatures, approvals, visible cost fields, ingest evidence, and prompt replay. It does not prove that an external model will obey the animation. Human review must still compare the generated clip with the approved storyboard and motion contract.

`BLOCKED` is a stop signal. Fix only the named blocker, rebuild affected handoff artifacts, rerun the same gate, and preserve accepted upstream assets.
