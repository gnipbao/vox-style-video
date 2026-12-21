# C-roll anchored portrait and product workflow

Use this route only when the user supplies one owned or authorized still portrait or product photo and wants that exact photographed subject placed inside a moving editorial collage. A talking-head video belongs to A-roll; topic-only visual explanation belongs to B-roll or full-explainer.

## Anchor contract

Choose exactly one subject type:

- `portrait`: freeze the photographed face, skin, hair, facial features, expression and eye-line. Express every new pose through a neck-down jointed paper-doll body wearing the declared `wardrobe_lock`. Keep print texture on the background only.
- `product`: freeze the whole photographed product, including silhouette, proportions, material, reflections, construction and every glyph listed in `label_lock`. When the product truly has no readable label, require `no_readable_label_confirmed: true`. Generate only the surrounding paper world.

Never describe a desired new facial expression, lip movement, product rotation, liquid simulation, label repair or relighting. A theme changes the surrounding art direction and safe background motion; it never changes the anchor contract.

## Create the manifest

Copy `assets/croll-project-template.json` to a user-approved project folder as `croll-project.json`. Set the subject type, anchor photo, exact locks, ratio, duration, registered theme, per-stage visible costs and shot list. Make shot durations sum exactly to `project.total_duration_seconds`. Put Chinese titles, subtitles, figures and labels in `post_text`.

For product mode use:

```json
{
  "subject_type": "product",
  "wardrobe_lock": "",
  "label_lock": ["ATELIER NO.7"],
  "no_readable_label_confirmed": false,
  "allowed_motion": "frozen-sticker-gentle-settle-only",
  "anchor_lock_id": "product-photo-anchor-v1",
  "anchor_prompt_signature": "CROLL_ANCHOR_LOCK:product-photo-anchor-v1",
  "freeze_prompt_signature": "CROLL_FREEZE_LOCK:product-photo-anchor-v1"
}
```

## Gate 1 — plan, theme and budget

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage plan
python3 scripts/scaffold_croll_handoff.py /absolute/path/to/croll-project.json --gate 1
```

Present the anchor, subject type, exact locks, theme, all shot meanings, durations, deterministic post text, base image-edit count, base video count and both budgets. Do not generate or submit anything. Advance only named IDs by setting `approvals.plan: approved`.

## Gate 2 — edit and approve keyframes

After rights confirmation, select the image-edit provider and model that are actually visible in the user's current UI. Set `generation.keyframe.route: manual-ui`, replace both `unselected` values, set `ui_selection_confirmed: true`, and record a positive visible keyframe cost. C-roll keyframes are manual jobs; `built-in-imagegen` is reserved for the full-explainer storyboard route.

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage keyframe
python3 scripts/scaffold_croll_handoff.py /absolute/path/to/croll-project.json --gate 2
```

The user personally submits each job with the same anchor photo plus its matching prompt. Keep the original edit result. Build an anchor comparison sheet:

```bash
python3 scripts/review_croll_anchor.py anchor.png keyframe.png anchor-vs-keyframe.png
```

For portraits compare identity, face, hair, expression and eye-line; for products compare silhouette, proportions, materials, reflections and every label glyph. The sheet supports human visual comparison; it does not prove pixel equivalence automatically. Mark only a visually inspected still `approvals.keyframe: accepted`.

## Gate 3 — animate with the anchor frozen

After a positive visible video cost:

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage video
python3 scripts/scaffold_croll_handoff.py /absolute/path/to/croll-project.json --gate 3
```

The user personally uploads the matching accepted keyframe, confirms model, ratio, duration and price, submits the job and preserves the original download. Every prompt contains the Vox core, theme, anchor, freeze and motion-contract locks.

Create a first/middle/last review sheet for each clip:

```bash
python3 scripts/review_clip.py downloaded.mp4 review-first-middle-last.png --frames 3
```

Reject any face, hair, expression, eye-line, product geometry, reflection or label drift; also reject invented text, internal cuts, perspective changes and anchor-background fusion. Mark only inspected clips `approvals.video: accepted`.

## Deliver the silent C-roll sequence

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage deliver
python3 scripts/assemble_croll_project.py /absolute/path/to/croll-project.json
```

The assembler strips generated audio, normalizes every accepted clip to the declared ratio and frame rate, and concatenates in manifest order. It preserves the anchor, keyframes and downloaded originals. Apply deterministic post text, narration and music in the parent edit.
