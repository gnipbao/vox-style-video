# Legacy manual Google Image 2 storyboard workflow

## Contract

Use this compatibility workflow only when the user explicitly asks to operate Google **Image 2** manually. New projects default to the direct built-in image2 route in `direct-storyboard-workflow.md`. Use one still per manifest beat, one output per request, and the project delivery ratio. Do not mix models inside one project.

The current UI label and price are authoritative. If the UI no longer exposes Image 2, stop and report the mismatch; do not silently substitute another model.

## Local preparation

1. Lock `project.orientation`, `project.aspect_ratio`, and `project.target_resolution`.
2. If a reference video exists, create its contact sheet with `review_clip.py` and record it in `storyboard.reference_contact_sheet`.
3. For schema 1.6, keep the Vox core fixed, select one registered shared theme, resolve its flat style fields, and set the composite, core and theme signatures exactly. Schema 1.4/1.5 projects retain their legacy topic-style contract.
4. Stop if `style.topic_style_id` is still `unset-topic-style`. Read [topic-style-presets.md](topic-style-presets.md), record the selection reason, and update the resolved style fields first.
5. Create one `storyboard_frames` item per beat.
6. Run:

```bash
python3 scripts/scaffold_storyboard_prompts.py /absolute/path/to/project.json
python3 scripts/validate_project.py /absolute/path/to/project.json --stage storyboard
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate storyboard-generation
```

Approve the image-generation count and retry allowance before the first Image 2 request. This legacy guide does not impose a separate storyboard price gate; the user remains responsible for any charge displayed by Google.

## Manual generation sequence

1. Give the user the generated `manual_handoff.storyboard_script`; do not control the browser.
2. The user reuses the same Flow project or Gemini conversation selected by the manifest.
3. The user selects Image creation, verifies Image 2, and sets 9:16 or 16:9 exactly.
4. The user generates `clip-01-beat-01` first and accepts it only as the master style anchor.
5. For every later frame, the user attaches that anchor, pastes one approved task, and generates one output.
6. The user downloads and renames accepted results according to the handoff packet.
7. Run `ingest_generated_media.py --phase storyboards` in dry-run mode, then again with `--apply`.
8. Compare imported frames with the style contract and prior accepted frames. Mark a frame `accepted` only after visual QA.
9. Update storyboard spending from the user's reported charged results.

Never use a rejected still as a later reference. Repair only the failed beat and keep the style signature unchanged.

## Handoff to Omni video

Before each video request:

- verify all matching storyboard frames are `accepted`
- attach the master style anchor plus the clip's opening and closing storyboard frames; add the middle beat when the visible UI limit permits
- name each attachment's role in the prompt
- include the exact composite `STYLE_LOCK`, immutable `VOX_CORE_LOCK`, and selected `TOPIC_STYLE_LOCK` signatures
- tell Omni to animate between approved frames without restyling
- use the prior accepted bridge frame only for temporal continuity

If the UI limit cannot hold every storyboard still, prioritize master style anchor → opening frame → closing frame → middle frame. The full storyboard remains the human QA target even when not every still is uploaded.

## Acceptance checks

- image dimensions match the selected orientation
- one frame exists for every beat and uses the correct narration anchor
- palette, paper, cutout keyline, halftone, grain, shadow, and composition density match the master style anchor
- every content-bearing beat renders only its approved exact text in the resolved language and keeps it inside the safe area
- visual-only beats contain no invented lettering, numerals, logos, watermarks, UI, or subtitles
- the opening and closing frames can serve as usable video start/end targets
