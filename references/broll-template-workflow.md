# B-roll template workflow

Use this route for a short cutaway, visual metaphor, insert shot, transition asset, or a silent multi-item sequence that sits under narration. A schema 1.2 pack may express a complete 15–60 second B-roll arc as multiple 1–10 second items and makes temporal QA evidence explicit; schema 1.0/1.1 remains compatible. This route is still not a generated talking head or a narrated full-explainer project.

## Root contract

One B-roll item expresses one spoken idea through one visual relationship. Keep the item reusable by separating content slots from stable style, motion and delivery locks.

The productive tension is creative metaphor vs repeatable template. A fully fixed scene becomes generic; a fully open prompt drifts. Keep these fields variable per item:

- `voiceover`, `meaning`, `emotion`, `visual_thesis`, and `action_verb`
- 3–6 `objects`
- semantic palette and `assembly_order`

Keep these fields locked per pack:

- base and B-roll style signatures
- material, edge, shadow and halftone treatment
- aspect ratio, target resolution, duration, fps, audio policy and safe area
- assemble-from-empty motion grammar
- text, logo, camera and scene-cut prohibitions
- one registered shared theme and its exact `THEME_LOCK`

Schema 1.1 also locks one narrative arc, central claim, fact table, total duration and deterministic post-text policy. Supported arcs are `timeline`, `how_it_works`, `pas`, `bab`, and `man_in_hole`. Each item expresses one role in that arc and references only declared fact IDs.

## Create a pack

1. Copy `assets/broll-pack-template.json` to a user-approved project folder as `broll-pack.json`.
2. Fill the pack metadata and generation budget from the user's visible UI. Zero is an unset placeholder, not a free-generation claim.
3. Choose the narrative arc before adding items. Make the sum of `items[].duration_seconds` equal `delivery.total_duration_seconds`; for vertical work, prefer one clear visual change every three to five seconds.
4. Add one item per short spoken line. Use stable IDs such as `broll-01`, keep one idea per item, and record exact deterministic post overlays in `post_text`.
5. Select the B-roll mechanism preset from `assets/broll-presets/registry.json`, then select one shared art-direction theme from `assets/theme-presets/registry.json`. Preserve all three locks in every still and video prompt.
6. Validate and scaffold Gate 1:

```bash
python3 scripts/validate_broll_pack.py /absolute/path/to/broll-pack.json --stage gate1
python3 scripts/scaffold_broll_pack.py /absolute/path/to/broll-pack.json --gate 1
```

## Gate 1 — metaphor approval

Deliver only `handoff.gate1_proposals`. Show each item's meaning, emotion, one-sentence visual thesis, objects, palette and assembly order. Do not generate an image or video.

Wait for approval. Update `items[].approvals.metaphor` to `approved` only for explicitly approved IDs. Use `revision-needed` for rejected directions. Partial batch approval is valid.

The metaphor passes when:

- it is understandable without text or narration transcript on screen
- it contains one relationship, not a list of literal nouns
- every object has an explanatory or motion role
- it can be assembled in 3–6 stable groups
- it does not require unauthorized logos, faces, products or source imagery

## Gate 2 — still specification and approval

After one or more metaphors are approved:

```bash
python3 scripts/validate_broll_pack.py /absolute/path/to/broll-pack.json --stage gate2
python3 scripts/scaffold_broll_pack.py /absolute/path/to/broll-pack.json --gate 2
```

The scaffold command creates a self-contained visual spec and a still prompt only for metaphor-approved items. Every output includes the Vox core, B-roll mechanism and theme locks. Generate or hand off those stills using the exact selected ratio. Never crop one approved orientation into another.

The still prompt must include all three style signatures, one dominant metaphor, 3–6 separable groups, clean color-field negative space and the pack's negative prompt. Critical text, numerals and brand marks remain prohibited in generated B-roll. Chinese titles, numbers, labels and subtitles declared in `post_text` are rendered deterministically after video QA.

Create a numbered contact sheet outside the scaffold, inspect it, and record exactly one terminal `<item-id>: still=approved` line per approved item in `handoff.gate2_qa`; duplicate or conflicting terminal records are invalid. Gate 3 requires that structured UTF-8 decision file plus genuine one-frame PNG/JPEG approved and empty stills; a timed or concatenated multi-frame stream renamed to `.png` or `.jpg` is rejected. Update `approvals.still` only after visual inspection; file existence, dimensions, and decoding alone are not creative acceptance.

## Gate 3 — video handoff and QA

After one or more stills are approved:

```bash
python3 scripts/validate_broll_pack.py /absolute/path/to/broll-pack.json --stage gate3
python3 scripts/scaffold_broll_pack.py /absolute/path/to/broll-pack.json --gate 3
```

This writes a manual generation guide, one prompt per approved item and `handoff.gate3_jobs`. Schema 1.2 packs emit Gate 3 job schema 1.1 with explicit `qa_artifacts`; legacy 1.0/1.1 packs retain Gate 3 job schema 1.0. It does not submit a generation request.

For each approved item:

1. Use a matching empty color-field first frame and the approved still as the exact completed last frame.
2. Assemble foundation → subject → connectors → action/result in one locked-off shot.
3. Keep the selected aspect ratio and requested duration; do not add sound.
4. The user checks the visible cost and submits personally.
5. Ingest the downloaded file without deleting the original.
6. Strip any generated audio deterministically before delivery.
7. Save and inspect the actual first frame, one-second interval contact sheet, actual last frame, and approved-still vs video-last-frame comparison at the manifest paths. Record exactly one terminal `<item-id>: video=accepted` line per accepted item in `handoff.gate3_qa`; duplicate or conflicting terminal records are invalid, and file existence is evidence mapping rather than creative acceptance.

For schema 1.2, every artifact path must be unique across items, stay under `handoff.root`, and avoid every handoff control path. Delivery validation decodes the image evidence and verifies that the output is the declared resolution, aspect ratio, duration, frame rate, codec, and silent audio state. The canonical `broll-template-schema.json` is a local `oneOf` facade over immutable 1.0, 1.1, and 1.2 schemas; use the matching version file when a consumer cannot resolve local relative references.

Mark `approvals.video` as `accepted` only when the motion and output pass. Regenerate only the failed item.

## Template-making mode

When the user asks for a reusable B-roll material template rather than one finished clip, return the pack itself plus:

- fixed fields: style, motion, delivery, prohibited content and gates
- slots: voiceover, meaning, metaphor, objects, palette and assembly order
- one filled example item
- one empty item users can duplicate
- the Gate 1, Gate 2 and Gate 3 commands
- the validation and rollback rule

Do not call a pack reusable if scene-specific nouns, a brand palette or one copyrighted reference are hidden in the locked fields.

## Failure routing

- Metaphor is vague: return to Gate 1; change the relationship or action verb.
- Still is cluttered or contains fake text: return to Gate 2; reduce objects before editing the video prompt.
- Motion is a fade or slow zoom: keep the accepted still, tighten assembly verbs and object order, then regenerate only that item.
- Last frame drifts: reinforce the approved still as the exact completed-frame contract.
- Opening color or paper stock drifts: keep the accepted still and lock the opening field to its approved background and the selected theme's material finish; do not impose a global ban on aged paper when the registered theme explicitly calls for it.
- Paper looks digitally flat: strengthen visible cut thickness, shallow layer shadows, brief contact, restrained micro-rebound, press-flat and settle timing.
- Paper becomes unapproved kraft, yellowed, dirty or over-wrinkled: reject the failed clip and restate that aging intensity comes only from the selected theme and approved still.
- Exact layer timing or editable occlusion is required: route to a layered timeline or HTML-rendered motion workflow.
- A real person, product or brand is required: verify rights and use a product/portrait-specific workflow instead of this generic template.

## Completion evidence

Structural validation proves the manifest, gate states and declared evidence files are coherent. Scaffold replay proves the expected files are produced for only the eligible items. Schema 1.2 `deliver` also proves that accepted items map to regular files for the output, actual first/last frames, temporal contact sheet and end-frame comparison. None of those checks proves image quality, video-model reliability or final creative effectiveness; those require actual still/video review.
