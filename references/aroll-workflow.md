# A-roll talking-head restyle workflow

Use this route only when the user supplies a real talking-head or presenter video and wants the existing performance restyled. Do not use it for a topic-only explainer, a still portrait, a product photo or generic B-roll. Route a still portrait or product photo through [croll-workflow.md](croll-workflow.md).

## Non-negotiable identity contract

Treat the source presenter as a photographic paper-cutout sticker. Preserve identity, facial features, expression, lip movements, eye-line, hands, gestures, body movement, timing, framing and direction frame for frame. Restyle only the silhouette edge, background and props.

Keep halftone, ink, grain and illustration treatment off the presenter’s face, skin and hair. Keep background objects away from the face and hands. Never ask the video model to invent a new pose, expression, camera move, cut or speaking rhythm.

## Create a project

1. Copy `assets/aroll-project-template.json` into a user-approved project folder as `aroll-project.json`.
2. Confirm the user owns or may process the presenter video and audio.
3. Probe the source with `ffprobe`. Set the delivery ratio explicitly; if it differs from the source, obtain reframe approval and set `aspect_reframe_confirmed: true`.
4. Split at sentence endings or natural pauses. Keep each segment at or below the declared safe duration and never above ten seconds. Preserve chronological order and avoid cutting inside a word.
5. Select one registered shared theme from `references/theme-presets.md`. The theme may change only background art direction and props.
6. Put Chinese titles, keywords, subtitles, numbers and data labels into `post_text`; keep `text.mode: post-deterministic`.

Validate and scaffold the plan:

```bash
python3 scripts/validate_aroll_project.py /absolute/path/to/aroll-project.json --stage plan
python3 scripts/scaffold_aroll_handoff.py /absolute/path/to/aroll-project.json --gate 1
```

## Gate 1 — segment and budget approval

Present the segment timecode, exact transcript, background content beats, post text and base generation count. Do not cut uploads or submit video generation yet. Only explicitly approved segment IDs advance.

When a theme is `auto` and the series has no accepted theme, use the same representative segment for four candidates. Obtain approval for the comparison budget, generate only that comparison, then stop for theme selection. Reuse an already accepted series theme without another bake-off.

## Gate 2 — local segment preparation and manual video packet

After at least one segment is approved and the visible per-generation cost is recorded:

```bash
python3 scripts/validate_aroll_project.py /absolute/path/to/aroll-project.json --stage handoff
python3 scripts/scaffold_aroll_handoff.py /absolute/path/to/aroll-project.json --gate 2
```

The scaffold cuts only approved source ranges, writes one protected video-edit prompt per segment and creates a manual job manifest. It never uploads the source, submits a paid request, logs in, reads credentials or handles payment.

For each segment, the user personally confirms the visible model, ratio, duration and price; uploads the matching source segment; pastes the matching prompt; downloads one candidate; and preserves the original download.

## Three-frame QA

Create a review sheet for each downloaded segment:

```bash
python3 scripts/review_clip.py /absolute/path/to/downloaded-segment.mp4 /absolute/path/to/review-first-middle-last.png --frames 3
```

Inspect first, middle and last frames for:

- identity, face, hair, expression, eye-line and hand fidelity
- lip shape and gesture continuity against the source segment
- preserved framing and orientation
- face/hand occlusion by background props
- fake text, logos, watermarks, internal cuts, sudden zooms or 3D drift

Mark `approvals.video: accepted` only after the three-frame comparison passes. Retry only failed segment IDs and stay within the approved allowance.

## Restore original audio and assemble

After every segment is accepted and its review sheet exists:

```bash
python3 scripts/validate_aroll_project.py /absolute/path/to/aroll-project.json --stage assemble
python3 scripts/assemble_aroll_project.py /absolute/path/to/aroll-project.json
```

The assembler discards generated audio, normalizes each accepted visual segment, restores the exact audio from its matching source segment and concatenates in manifest order. It never moves or deletes source files or downloaded originals.

Do not claim that remuxing proves lip-sync. The QA comparison remains the acceptance evidence; assembly only preserves the source audio timing contract.
