---
name: vox-style-video
description: Plan, storyboard, review, and assemble original editorial paper-collage videos with manual video-generation handoff. Use for Vox-inspired explainers, talking-head A-roll restyling, silent collage B-roll, anchored portrait/product C-roll, or theme selection and local assembly within these workflows. Not for generic video editing or copying Vox branding.
---

# Create editorial paper-collage A-roll, B-roll, C-roll, and explainers

Create identity-locked A-roll restyles, complete explainers, drop-in B-roll assets, or anchored portrait/product C-roll. Keep the explanatory editorial grammar fixed while adapting art direction through one of ten registered themes. Generate full-explainer storyboards directly after approval; keep every paid video stage manual-guided, then review, restore or discard audio as required, ingest, and assemble downloaded clips locally.

Run the script examples with the working directory set to the folder containing this `SKILL.md`, so `scripts/`, `references/`, and `assets/` resolve correctly.

## First-run and capability check

- Read [README.md](README.md) for installation, the offline demo, dependencies, and current limitations. Run `python3 scripts/doctor.py --planning-only` before local planning; omit `--planning-only` before media work.
- Keep manifests, downloads, prompts, media, and QA reports in a user-approved project directory **outside** this source or installed Skill folder. Treat this package as read-mostly; never publish a surrounding workspace containing private projects.
- If the user asks only for a plan, prompt, template, or inspection, stop at that artifact. Do not infer permission to generate, spend, install, or publish.
- Direct Full Explainer storyboards require a host with the documented built-in image tool and local reference-image support. Check the actual callable tool before promising execution. If unavailable, deliver the plan and prompts with `generation blocked: built-in storyboard tool unavailable`; keep frames planned and explain the missing capability. Do not silently substitute a provider or simulate acceptance.
- Provider/model names and duration sets in these manifests are bundled adapter contracts, not a live capability registry. Confirm model, duration, ratio, upload slots, and price against the user's current UI before generation. If it does not match a supported adapter, stop at handoff or extend and test the adapter explicitly; never rename an unrelated model to pass validation.

## Core contract

- Route among four artifact modes before selecting a template. Use `a-roll` for an existing talking-head video whose performance must survive restyling; `b-roll-template` for topic-driven cutaways and visual metaphors; `c-roll` for one still portrait or product photo whose photographed anchor must stay fixed; and `full-explainer` for a complete generated narrated arc. Do not mix their manifests or approval states.
- In A-roll mode, preserve the real presenter’s identity, face, expression, mouth shapes, lip timing, eye-line, hair, hands, gestures, movement, chronology, framing and direction frame for frame. Make the presenter a photographic paper-cutout sticker; restyle only the silhouette edge, background and props. Keep print texture off face, skin and hair, then discard generated audio and restore the matching source audio locally.
- In B-roll mode, one spoken idea maps to one visual metaphor and 3–6 separable paper groups. Lock reusable pack fields separately from per-item content slots.
- In portrait C-roll, preserve the photographed face, skin, hair, features, expression and eye-line. Express new poses only with a neck-down paper-doll body in the exact locked wardrobe. In product C-roll, preserve the whole product's silhouette, proportions, material, reflections, construction and every locked label glyph. Generate and animate only the surrounding paper world; reject any anchor drift frame by frame.
- Use B-roll schema 1.2 for new packs and preserve the immutable 1.0/1.1 contracts through the versioned schema facade. Select one narrative arc, maintain a fact table, make item durations sum exactly to the declared total, keep one idea per item, require `objects` and `assembly_order` to contain the same unique groups, and render Chinese titles, numbers, labels and subtitles deterministically in post.
- Enforce three B-roll gates: approve metaphor before still work, approve the still before video work, then inspect temporal assembly and last-frame fidelity before acceptance. In a batch, advance only explicitly approved IDs.
- For every track, resolve exactly one of the 10 themes from `assets/theme-presets/registry.json`. Preserve the Vox core plus the track lock: `PRESENTER_LOCK` for A-roll, `BROLL_STYLE_LOCK` for B-roll, portrait/product `CROLL_ANCHOR_LOCK` and `CROLL_FREEZE_LOCK` for C-roll, or the full-explainer motion contract. Append the exact `THEME_LOCK` and registered `DISTINCTIVENESS_LOCK`; require the theme's visual tokens, palette hierarchy, shape language and rendering rule while excluding its neighboring-theme tokens. Apply this contract only to A-roll backgrounds/props and outside C-roll's protected anchor. A theme may change palette, materials, background props, composition and safe paper motion; it may never loosen identity, anchor, fact, narrative, text, gate or dimensional locks.
- Resolve the selected theme's registered narration profile only for Full Explainer. Store its `narration_profile_id`, repeat the exact `NARRATION_LOCK`, and use the resolved tone, pace, cadence, emphasis and avoid rules in every video prompt. The profile changes delivery, never the approved words, facts or declared language. A-roll restores source audio; B-roll and C-roll remain silent and may inherit narration only from their parent edit.
- The bundled Google Flow / Gemini Omni Flash adapter defaults to a 30-second, 9:16, faceless explainer made from three 10-second clips and validates 4, 6, 8, or 10 seconds per generation. Use it only when those choices are available in the user's current UI.
- Support vertical `9:16` and horizontal `16:9` as first-class delivery profiles. Use `1080×1920` and `1920×1080` respectively as post-production targets. Generate directly in the selected ratio; never crop one approved storyboard package into the other.
- Resolve theme layouts and local media checks for conditional `1:1` and `3:4` profiles as well. Use them only when the user's current generation UI visibly supports the exact selected ratio and duration; otherwise revise the manifest before generation. Theme coverage is not provider-capability proof.
- Keep the legacy direct-Gemini adapter default at 27 seconds as three 9-second clips. Ten seconds is this Skill's current per-clip ceiling, not a universal provider limit.
- Use schema 1.6 `manual-guided` mode for new full explainers. Keep `manual_handoff.browser_automation` set to `disabled`. Preserve schema 1.4/1.5 compatibility for existing projects.
- For new schema 1.6 plans, keep `production_gate.director_contract_required: true`. Fill `director.arc`, the concrete selection reason, `hook_type`, `ending`, and every beat's `framing`. Use at least two of `system-wide`, `subject`, and `detail` inside each clip, plus at least two safe camera policies across a multi-clip sequence; record a specific exception instead of silently repeating coverage.
- Treat `papercraft-diorama-stop-motion-v1` as an explicit Full Explainer production profile, not a default and not an eleventh theme. When selected, repeat `PAPERCRAFT_PHYSICS_LOCK:papercraft-diorama-stop-motion-v1`, define one hinge/pull-tab/slider/rotating-disc mechanism per clip, and give every beat a foreground, midground knowledge object, background, far-background, and shadow-interaction plan. Without the profile fields, do not impose this diorama contract.
- Generate exactly two image2 prompts per clip for new full explainers: the opening beat and closing beat. Lock `storyboard.generation_mode` to `first-last-per-clip`, `storyboard.reference_pack_mode` to `first-last`, `storyboard.provider` to `built-in-imagegen`, and `storyboard.model` to `gpt-image-2`; keep middle beats as motion-contract instructions instead of paid stills.
- Encode animation as a replayable contract: one clip-level opening/closing/camera/hold/concurrency policy and one beat-level layer-group entry → action → settle sequence. Generate prompts from that contract and reject generic filler motion.
- For schema 1.6 full explainers, lock immutable `vox-editorial-core-v1` plus one registered shared theme and resolve them into `STYLE_LOCK:vox-editorial-core-v1--[theme-id]`. Reuse the composite, core and theme signatures verbatim in every image2 and Omni prompt.
- Let the registered theme control palette, materials, composition, typography policy and safe motion. Fill `topic_motifs` and `topic_avoid` with evidence objects from the brief; an optional legacy topic preset may act only as a content adapter and may not override the shared theme or Vox core.
- Make the first accepted image2 still the master style anchor. Pass it as `referenced_image_paths` for every later storyboard request, then attach exactly the matching clip's accepted opening and closing stills to the video request.
- Use “editorial paper-collage explainer” in generation prompts. Do not request Vox logos, fonts, footage, or exact trade dress.
- Keep one Flow project or one Gemini conversation per video so later clips can reuse the same assets, style, narrator, and history.
- Obtain approval for the complete plan, planned storyboard generation count, retry allowance, and video budget before generation. Plan approval authorizes the listed direct storyboard calls; do not add a second image-price gate. Never make an unapproved retry.
- Treat the cost shown by the user's current Flow or Gemini video UI as authoritative. Ask the user to report charged video results and update the manifest ledger.
- New Flow templates use `generation.credits_per_generation: 0` to mean unconfirmed, not free. Replace it only with the currently visible quote; a proposed template budget is not user approval or evidence of pricing.
- Never invoke Browser, Computer Use, Playwright, AppleScript, or coordinate automation for the manual video stage. Never handle passwords, two-factor codes, cookies, video-generation submission, or payment confirmation. The built-in image2 call is the only direct generation route in this skill.
- Require the user to hold rights to uploaded product, brand, portrait, audio, and reference assets.
- Use a single master narration in post when native voices drift between clips. Treat generated narration as a timing guide unless the user accepts it as final.
- For every new full explainer use `storyboard.text_mode: adaptive-integrated`. Decide generated typography on opening and closing beats from meaning: integrate a short exact headline, date, statistic, named label, comparison, or CTA when it materially improves comprehension; otherwise keep that boundary frame visual-only and prohibit invented lettering. Never create a new global no-text project.
- Treat a theme bake-off as declared evidence. `visual-only-partial` may compare palette, material, shape, composition and continuity but must record `typography_evaluated: false`; a 2×2 no-text contact board never proves complete theme distinctiveness. Use a full-resolution `type-aware` representative frame with the same short exact string when typography distinguishes candidates or neighboring themes converge. Full Explainer may integrate the declared string; A-roll, B-roll and C-roll add it deterministically in post.
- In schema 1.6 prompts, require `TEXT_CONTRACT_PRECEDENCE:declared-exact-text-v1`: explicitly approved boundary-frame `onscreen_text` outranks a theme's generic post-only wording, while the theme continues to control typographic appearance. Undeclared text, subtitles, long copy and middle-beat text remain deterministic post typography.
- Require Python 3.10+ plus `ffmpeg` and `ffprobe` for media ingest, review, and assembly. Local helpers use only the Python standard library. Stop with the reported missing dependency instead of bypassing validation.
- Keep A-roll, B-roll and C-roll media generation `manual-guided`. Their scaffolds write local segments or shots, prompts and job manifests but never submit paid requests, upload files, read credentials, or claim an unset model price.

### Text mode and language contract

A-roll, B-roll and C-roll use deterministic post text by default. Keep Chinese titles, keywords, subtitles, years, figures and data labels out of their generated media requests; store exact strings and relative timing in `post_text`, then hand them to the post editor with the registered `typography_signature`. The current A/B/C assemblers restore or discard audio and concatenate accepted media but do not typeset these overlays. Do not claim an A/B/C final already contains its `post_text` unless an editor-rendered artifact has been inspected. The adaptive integrated contract below applies to new full explainers.

Set `storyboard.text_language` to the user's explicit `zh-CN`, `en-US`, or `zh-CN+en-US` request. When the user does not specify a language, set it to `auto`: resolve from `project.language` first, then the title, brief, narration, and audience. A Chinese project containing an English brand name remains Chinese unless the brief is genuinely bilingual. Record both requested and resolved language in the approval packet.

For every generated opening or closing beat that needs text, put short exact strings in `beat.onscreen_text`, define `text_layout`, and include `TEXT_LANGUAGE_RESOLVED:<language>` plus `TEXT_FIDELITY_LOCK:<language>` in the image2 prompt. For a visual-only boundary beat, omit both fields and include `TEXT_POLICY_LOCK:visual-only-beat`; do not create an empty title card. In `first-last` mode, do not put integrated image typography on ungenerated middle beats: move essential wording to an opening/closing keyframe, split the clip, or render it deterministically in post. Require at least one text-bearing boundary beat in every new full explainer so adaptive mode cannot silently become global no-text. In Omni prompts preserve approved text with `TEXT_PRESERVATION_LOCK:<language>`; clips without approved text use `TEXT_POLICY_LOCK:visual-only-clip`. For bilingual text, store paired `zh-CN` and `en-US` values with equal counts. `one-image-per-beat`, `three-frame`, `integrated-exact`, and `post-deterministic` remain compatibility modes for existing manifests; only a fully accepted legacy storyboard package may retain `post-deterministic`.

## Mode router

Choose `a-roll` when the user supplies a real presenter or talking-head video and asks to convert that existing performance into paper collage. Read [references/aroll-workflow.md](references/aroll-workflow.md) and [references/theme-presets.md](references/theme-presets.md) completely before planning, prompting, reviewing or assembling A-roll.

Choose `b-roll-template` when the user asks for B-roll, collage B-roll, 纸拼贴配画面, a visual-metaphor insert, a transition asset, a reusable material template, or a silent multi-item sequence where each spoken line becomes one short clip. Read [references/broll-template-workflow.md](references/broll-template-workflow.md) and [references/theme-presets.md](references/theme-presets.md) completely and follow the B-roll workflow below.

Choose `c-roll` when the user supplies one still portrait or product photo and asks to place that exact subject inside a moving collage. Read [references/croll-workflow.md](references/croll-workflow.md) and [references/theme-presets.md](references/theme-presets.md) completely before planning, prompting, reviewing or assembling C-roll.

Choose `full-explainer` when the user wants a complete narrative with hook, mechanism, proof/action, multiple connected clips, master narration, subtitles or final composition. Read [references/theme-presets.md](references/theme-presets.md) before choosing its schema 1.6 art direction, then follow the full-explainer workflow.

If the request includes multiple tracks, make the main edit the parent and keep separate A-roll, B-roll, C-roll and full-explainer manifests. Do not mix one track's approval states or artifacts into another manifest.

## Workflow

### A-roll route

### A1. Define and validate the source plan

Require an owned or authorized talking-head video with audio. Copy [assets/aroll-project-template.json](assets/aroll-project-template.json) to a user-approved project folder as `aroll-project.json`. Probe the source, confirm the delivery ratio, set `aspect_reframe_confirmed` when source and target differ, choose a registered shared theme, and split only at sentence endings or natural pauses. Keep every segment within `generation.max_segment_duration_seconds` and never above ten seconds.

Put optional background props in `content_beats`. Put Chinese titles, keywords, subtitles, numbers and data in `post_text`; do not ask the video model to draw them.

```bash
python3 scripts/validate_aroll_project.py /absolute/path/to/aroll-project.json --stage plan
python3 scripts/scaffold_aroll_handoff.py /absolute/path/to/aroll-project.json --gate 1
```

### A2. Gate 1 — approve segments, theme and budget

Present exact timecodes, transcript, background beats, post text, base video call count, retry allowance and visible budget. Do not cut upload segments or generate video. Advance only IDs explicitly marked `approvals.plan: approved`.

For `auto` theme on a new series, rank and present four candidates using `scripts/list_theme_presets.py --topic`. Use the same representative segment for an approved low-cost bake-off, declare `visual-only-partial` or `type-aware`, then stop for selection. If neighboring candidates remain similar, rerun one full-resolution type-aware frame rather than judging typography from a tiny contact sheet. Reuse an accepted series theme without another bake-off.

### A3. Gate 2 — prepare the manual video-edit packet

After plan approval, rights confirmation and a positive visible per-generation cost:

```bash
python3 scripts/validate_aroll_project.py /absolute/path/to/aroll-project.json --stage handoff
python3 scripts/scaffold_aroll_handoff.py /absolute/path/to/aroll-project.json --gate 2
```

The scaffold cuts only approved ranges and writes one Vox/theme/distinctiveness/presenter-lock prompt and manual job per eligible segment. The user confirms the current UI settings and price, uploads the matching source segment, submits personally, preserves the original download and places it at the declared path.

### A4. Inspect and assemble

Create a first/middle/last review sheet for every downloaded segment:

```bash
python3 scripts/review_clip.py /absolute/path/to/downloaded.mp4 /absolute/path/to/review.png --frames 3
```

Compare identity, face, hair, mouth shapes, eye-line, hands, gestures, framing and chronology to the matching source segment. Reject face texture, occlusion, invented text, internal reconstruction or performance drift. Mark only reviewed clips `accepted`, then restore the exact source-segment audio and assemble:

```bash
python3 scripts/validate_aroll_project.py /absolute/path/to/aroll-project.json --stage assemble
python3 scripts/assemble_aroll_project.py /absolute/path/to/aroll-project.json
```

Assembly proves file mapping, normalization and source-audio restoration, not lip-sync quality; the visual comparison remains the acceptance evidence.

### B-roll template route

### B1. Define the reusable pack

Collect the spoken lines, intended placement, audience, language, ratio, total duration, owned references, rights constraints and visible generation budget. Select `timeline`, `how_it_works`, `pas`, `bab`, or `man_in_hole`; build a fact table before metaphors. Default to 9:16, five seconds per item, 24 fps, silent delivery, `halftone-paper-collage-assembly-v1`, and `newsprint-editorial`. Treat five seconds as a rhythm default, not a model capability claim; confirm each requested duration in the selected UI.

Copy [assets/broll-pack-template.json](assets/broll-pack-template.json) to a user-approved project folder as `broll-pack.json`. Resolve the mechanism from [assets/broll-presets/registry.json](assets/broll-presets/registry.json) and one shared theme from [assets/theme-presets/registry.json](assets/theme-presets/registry.json). For each item, fill one narrative role, fact references, duration, meaning, visual thesis, action verb, 3–6 objects, semantic palette, deterministic assembly order and optional post text. Require the item-duration sum to match `delivery.total_duration_seconds`.

Validate and create only the Gate 1 proposal packet:

```bash
python3 scripts/validate_broll_pack.py /absolute/path/to/broll-pack.json --stage gate1
python3 scripts/scaffold_broll_pack.py /absolute/path/to/broll-pack.json --gate 1
```

### B2. Gate 1 — approve the metaphor

Present the fact table, arc, total duration and `handoff.gate1_proposals`, then stop. Do not generate stills or videos. After the user responds, set `approvals.metaphor` to `approved` only for named approved IDs; set rejected directions to `revision-needed` and leave unmentioned items unchanged.

### B3. Gate 2 — create and approve stills

Validate and scaffold only metaphor-approved items:

```bash
python3 scripts/validate_broll_pack.py /absolute/path/to/broll-pack.json --stage gate2
python3 scripts/scaffold_broll_pack.py /absolute/path/to/broll-pack.json --gate 2
```

Use the generated visual specs and still prompts to generate or manually hand off final stills. Create a numbered contact sheet, inspect every image, and record exactly one terminal approval line `<item-id>: still=approved` per approved item in `handoff.gate2_qa` (for example, `broll-01: still=approved`); duplicate or conflicting terminal lines are invalid. Gate 3 requires this item-bound decision file plus genuine one-frame PNG/JPEG approved and empty stills; timed or concatenated multi-frame media renamed with an image suffix is rejected. Technical file checks do not equal creative approval. Stop again and update `approvals.still` only after explicit user approval.

### B4. Gate 3 — create the manual video packet

Validate and scaffold only still-approved items:

```bash
python3 scripts/validate_broll_pack.py /absolute/path/to/broll-pack.json --stage gate3
python3 scripts/scaffold_broll_pack.py /absolute/path/to/broll-pack.json --gate 3
```

Give the user `handoff.video_generation_guide` and `handoff.gate3_jobs`. Each job uses a matching empty color field as the first-frame contract and the approved still as the exact completed last-frame contract. The user confirms the visible price, submits personally, downloads the result, and keeps the original.

Keep every schema 1.2 artifact path unique after Unicode normalization and case folding, project-relative, symlink-safe, and under `handoff.root`; never let two items share a prompt, frame, output, or QA path. Strip audio deterministically, then inspect a one-second interval contact sheet, the actual first frame and the video-last-frame vs approved-still comparison. Record exactly one terminal acceptance line `<item-id>: video=accepted` per accepted item in `handoff.gate3_qa` (for example, `broll-01: video=accepted`); duplicate or conflicting terminal lines are invalid. Delivery validation must decode the declared images/video and check target resolution, ratio, duration, frame rate, codec, and no-audio state; this technical proof still does not replace human motion/final-frame approval. Regenerate only failed IDs. Validate complete delivery with:

```bash
python3 scripts/validate_broll_pack.py /absolute/path/to/broll-pack.json --stage deliver
```

### B5. Template handoff

When the user asked for a reusable material template rather than immediate generation, deliver `broll-pack.json`, one filled example item, one duplicable empty item shape, the narrative arc, mechanism preset, shared theme ID, three gate commands and rollback rule. A reusable template must not hide scene nouns, brand colors or copyrighted references inside locked pack fields.

### C-roll route

### C1. Define the anchored-photo project

Require one owned or authorized portrait or product image. Copy [assets/croll-project-template.json](assets/croll-project-template.json) to a user-approved folder as `croll-project.json`. Set `project.subject_type` to `portrait` or `product`, choose one registered theme, make shot durations sum exactly to the declared total, and keep generated media silent with deterministic `post_text`.

For portraits, require the exact wardrobe and keep the photographic face/hair/expression/eye-line frozen; permit only neck-down paper-doll articulation. For products, list every exact readable label string or confirm that no readable label exists; freeze product geometry, material, reflections and label glyphs.

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage plan
python3 scripts/scaffold_croll_handoff.py /absolute/path/to/croll-project.json --gate 1
```

### C2. Gate 2 — edit and approve keyframes

After explicit shot approval and rights confirmation, select the image-edit provider and model actually visible in the user's current UI. Keep `generation.keyframe.route: manual-ui`, replace both `unselected` values, set `ui_selection_confirmed: true`, and record a positive visible keyframe cost:

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage keyframe
python3 scripts/scaffold_croll_handoff.py /absolute/path/to/croll-project.json --gate 2
```

The user personally submits the same anchor photo for every eligible keyframe edit. Create `anchor-vs-keyframe` evidence with `scripts/review_croll_anchor.py`; accept only when human visual comparison finds no observable portrait or product/label drift. The sheet is comparison evidence, not an automatic pixel-equivalence test. Advance only accepted IDs.

### C3. Gate 3 — freeze, animate and inspect

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage video
python3 scripts/scaffold_croll_handoff.py /absolute/path/to/croll-project.json --gate 3
```

The user submits each accepted keyframe personally. Every prompt carries the Vox core, theme, anchor, freeze and motion-contract locks. Create a first/middle/last sheet with `review_clip.py --frames 3`; reject identity, expression, eye-line, wardrobe, shape, reflection or label drift.

After every shot is accepted:

```bash
python3 scripts/validate_croll_project.py /absolute/path/to/croll-project.json --stage deliver
python3 scripts/assemble_croll_project.py /absolute/path/to/croll-project.json
```

Assembly strips generated audio, normalizes accepted clips and concatenates them without moving or deleting originals.

### Full explainer route

### 1. Define the brief

Collect only the missing essentials:

- product or topic
- content domain, era, evidence type, and emotional register when they are not obvious from the topic
- audience
- one central claim
- evidence or source for the claim
- desired action
- language
- delivery orientation: vertical 9:16 or horizontal 16:9
- owned reference assets
- mandatory or prohibited wording

Use these defaults when the user does not specify them: faceless mode, 9:16, one language, and Google Flow with Gemini Omni Flash. When a reference video is supplied, preserve its aspect ratio unless the user requests another delivery profile. The Flow route uses 30 seconds as three 10-second clips. Use the 27-second, three 9-second structure only for direct Gemini compatibility. Select a narrative arc, explain why it fits this claim, choose the hook type and ending, then assign coverage before prompting. Read [references/story-and-style.md](references/story-and-style.md), [references/topic-style-presets.md](references/topic-style-presets.md), and [references/motion-and-production-gates.md](references/motion-and-production-gates.md) before designing the narrative, visual system, or animation.

### 2. Create the project plan

Choose the provider before copying a template:

- Google Flow + Gemini Omni Flash: copy [assets/project-flow-template.json](assets/project-flow-template.json).
- Direct Gemini compatibility mode: copy [assets/project-template.json](assets/project-template.json).

Save the chosen schema 1.6 template in a user-approved project folder as `project.json`. Fill the brief, director plan, per-beat framing, orientation, target resolution, provider settings, direct image2 storyboard ledger, shared theme, manual video handoff, production gate, assets, clip voiceover, visual beats, clip motion contracts, beat motion objects, storyboard-frame paths, video prompt paths, and output paths. For horizontal delivery set `horizontal`, `16:9`, `1920×1080`; for vertical use `vertical`, `9:16`, `1080×1920`; for portrait use `portrait`, `3:4`, `1080×1440`; and for square use `square`, `1:1`, `1080×1080`.

Automatically select one of the ten registered themes from the brief before scaffolding prompts. Keep `theme_selection_mode: auto-from-brief`, explain the choice in `style.theme_selection_reason`, fill topic evidence motifs and avoids, then use `scripts/apply_theme_preset.py` to resolve the registry fields. Ask the user only when materially different directions remain equally plausible. Keep `style.core_style_id` and `style.core_invariants` unchanged. Use an optional [topic-style-presets.md](references/topic-style-presets.md) adapter only for evidence vocabulary; it may not overwrite the theme.

Enable [assets/craft-profiles/papercraft-diorama-stop-motion-v1.json](assets/craft-profiles/papercraft-diorama-stop-motion-v1.json) only when the brief materially benefits from visible paper mechanics and layered diorama depth. Add the exact craft profile ID/signature, set `production_gate.material_provenance_required: true`, set every active clip's `motion_contract.max_simultaneous_actions` to `1`, define one `paper_mechanism` per clip, and one `depth_plan` per beat. The three physics fields are closed tokens, not free prose: `stepped_motion: deliberate-stepped-increments`, `micro_rebound: at-most-one-restrained-after-contact`, and `settle_lock: press-flat-settle-before-next-action`. Replay all four profile negative rules as executable prompt lines. Keep selected-theme materials authoritative and reject accidental kraft, yellowing, dirt, distress, or heavy wrinkles unless that theme and the accepted style anchor explicitly contain them.

If the user supplies a reference video, run `review_clip.py` and record its contact sheet in `storyboard.reference_contact_sheet`. Translate its reproducible visual tokens into `project.style`; do not copy logos, proprietary fonts, exact frames, or trade dress.

Create one video prompt file per clip from the schema 1.6 motion contract. New templates set `production_gate.prompt_replay_mode: canonical-exact-v1`: storyboard and video prompt files are sealed outputs of their deterministic scaffolds. To refine one, update the manifest and regenerate it; do not append or hand-edit instructions. Keep every spoken phrase byte-for-byte intact inside exactly one `## Narration lock` section; do not cut sentences at clip boundaries. The scaffold includes the composite, Vox core and registered theme signatures, `DIRECTOR_PLAN_LOCK:vox-director-plan-v1`, and `MOTION_CONTRACT_LOCK:vox-paper-motion-v1`; it replays the director choice, framing, camera policy, every beat's entry/action/settle contract, and one exact per-beat approved-text ledger. Exact-mode validation rejects any byte-level drift—including missing, stale, duplicated, Markdown-wrapped, or appended instructions—even when the correct value is also present. When the papercraft profile is active, it also replays the four-plane depth and paper-mechanism contract. Director and papercraft contracts require exact mode and cannot downgrade it; older ordinary manifests without either new contract may omit the mode and retain structural replay.

Create exactly two locked image2 storyboard prompts per clip, mapped to the first and last beat. Keep all middle-beat motion objects in the video prompt but do not generate middle stills:

```bash
python3 scripts/scaffold_storyboard_prompts.py /absolute/path/to/project.json
python3 scripts/scaffold_video_prompts.py /absolute/path/to/project.json
```

Create the consolidated storyboard script, manual video guide, download manifest, and download folders:

```bash
python3 scripts/build_manual_handoff.py /absolute/path/to/project.json
```

Validate the plan:

```bash
python3 scripts/validate_project.py /absolute/path/to/project.json --stage plan
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate plan
```

### 3. Present the approval packet

Show the user:

- one-sentence angle
- complete narration
- timed multi-clip storyboard
- selected vertical or horizontal profile
- visual system
- selected registered theme, its reason, and the topic evidence motifs it carries while preserving the Vox core
- director arc and selection reason, hook type, ending, per-clip coverage mix, and cross-clip camera variation
- the optional papercraft profile, mechanism per clip, four-plane depth plans, and exact physics lock when active
- selected narration profile, its tone/pace/cadence and the exact `NARRATION_LOCK`
- image2 opening/closing frame list, style anchor, and storyboard prompts
- generated `storyboard-script.md`, `video-generation-guide.md`, and exact download filenames
- adaptive raw-image text policy: `text_mode`, requested and resolved language, the reason each beat does or does not need text, every exact string and layout, and the blank-card fallback when a required string fails
- exact two-frame upload list per clip: opening → closing
- exact prompts
- planned image2 generation count, direct retry allowance, and manual video generation budget
- known risks, especially voice and generated text

Wait for explicit approval. If the user approves a fixed budget such as “three clips plus one retry each,” keep the guide within that allowance. Ask again before recommending any extra generation.

### 4. Generate image2 storyboards directly

Read [references/direct-storyboard-workflow.md](references/direct-storyboard-workflow.md) completely. Mark storyboard prompts approved, then validate:

```bash
python3 scripts/validate_project.py /absolute/path/to/project.json --stage storyboard
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate storyboard-generation
```

When the gate is `PASS`, call the built-in image generator directly for the first clip's opening frame with no reference image and save the accepted result to `storyboard.style_anchor_image`. Generate that clip's closing frame, then every later clip's opening and closing frame, each in its own call with the accepted anchor in `referenced_image_paths`. Save every result directly to its declared `image_file`. Do not generate middle stills, ask the user to operate Image 2, request a storyboard price confirmation, or add a second approval gate.

### 5. Inspect storyboards and prepare video handoff

Run the direct storyboard inspection report after files are saved:

```bash
python3 scripts/inspect_direct_storyboards.py /absolute/path/to/project.json
```

Inspect every frame visually. Mark it `accepted` only when it passes the storyboard checks; the report proves dimensions and file mapping, not artistic quality. A failed frame may be retried only inside the approved allowance and must keep the same anchor and style signatures.

Validate generation readiness:

```bash
python3 scripts/validate_project.py /absolute/path/to/project.json --stage generate
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate video-generation
```

Give the user `manual_handoff.video_generation_guide` only after this validation passes.

### 6. User generates clips manually

For each clip:

1. The user reuses the same Flow project or Gemini conversation.
2. The user selects the guide's model, aspect ratio, output count, and exact duration.
3. The user uploads exactly the accepted opening frame followed by the accepted closing frame and pastes the approved prompt exactly.
4. The user checks the visible price against the approved budget and submits personally.
5. The user downloads an accepted result, renames it to the task filename, and places it in `manual_handoff.video_download_dir`.

If a clip fails, classify the defect and give the user the smallest repair prompt from [references/prompt-contract.md](references/prompt-contract.md). Preserve accepted composition and timing. Do not recommend regenerating unrelated clips.

### 7. Ingest, review, and assemble locally

Run clip intake in dry-run mode, then copy validated files. This script never moves or deletes originals:

```bash
python3 scripts/ingest_generated_media.py /absolute/path/to/project.json --phase clips
python3 scripts/ingest_generated_media.py /absolute/path/to/project.json --phase clips --apply
```

Applied intake writes ingest report 1.1 with source filename, target mapping, live media metadata, byte size, and SHA-256 for every clip. Assembly validation binds the report to every manifest clip in order, re-probes the current targets, checks duration/ratio/frame-rate/audio consistency, and rejects any post-ingest replacement whose size or hash changed. Legacy report 1.0 is re-probed with an explicit warning and should be regenerated when possible.

Create a review sheet for every imported clip, inspect the QA rubric, and mark only accepted clips `accepted`:

```bash
python3 scripts/review_clip.py /absolute/path/to/clip.mp4 /absolute/path/to/review.png
```

After all accepted clip files exist, validate them:

```bash
python3 scripts/validate_project.py /absolute/path/to/project.json --stage assemble
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate assembly
```

Assemble in manifest order:

```bash
python3 scripts/assemble_project.py /absolute/path/to/project.json
```

When `audio.master_voice_path` is set, replace native clip audio with that single narration track. Keep approved integrated image typography unchanged; add subtitles, long legal copy, music, and any renderer-only accessibility layer after visual assembly.

### 8. Run final QA

Read [references/qa-rubric.md](references/qa-rubric.md). Verify story, claims, product fidelity, visual consistency, transitions, text, audio, duration, and rights. Report unresolved defects and do not label the result final when a blocking defect remains.

## Boundaries and anti-patterns

- Keep video generation manual-guided. Storyboard generation is directly routed through built-in image2 only after plan approval; do not substitute Browser, Computer Use, external image APIs, or filename guessing.
- Do not treat successful media ingest as creative acceptance. Inspect each storyboard and clip before changing its status to `accepted`.
- Do not move or delete original downloads. Use `--overwrite` only after explicit replacement intent.
- Do not copy Vox branding, proprietary fonts, exact frames, or trade dress; preserve only the explanatory editorial grammar.

## Quality Gate

- After package or cross-route changes, run `python3 scripts/run_checks.py`; `--quick` checks structure only and is not media or generation evidence. Follow [RELEASING.md](RELEASING.md) before describing a public release as ready.
- For A-roll, require source rights, chronological non-overlapping segments, the core/theme/presenter locks, safe source-local artifacts, manual submission, first/middle/last identity QA, accepted status before assembly and exact source-audio restoration. Run `python3 scripts/test_aroll_workflow.py` after changing this branch.
- For B-roll packs, require coherent gate states, fact references, exact total duration, unique artifact paths contained by `handoff.root`, the same unique objects in the still and assembly order, all three style locks in still/video prompts, partial-batch isolation, `manual_submission_required: true`, item-bound Gate 2/3 QA, video acceptance only after still approval, and decodable schema 1.2 delivery evidence for the actual first frame, temporal contact sheet, actual last frame, approved-still comparison, and silent output video. Run `python3 scripts/test_broll_workflow.py` after changing this branch.
- For C-roll, require source rights, a confirmed `manual-ui` keyframe route, the correct portrait/product anchor and freeze locks, exact wardrobe or label declarations, human keyframe comparison evidence, first/middle/last video QA, positive per-stage costs and silent accepted output. Run `python3 scripts/test_croll_workflow.py` after changing this branch.
- Require exactly 10 valid theme layouts across A-roll, B-roll, C-roll and full-explainer, with safe motion grammar and resolution for every supported ratio. Run `python3 scripts/test_theme_presets.py` after changing themes or their resolver. Run `python3 scripts/test_delivery_profiles.py` after changing full-explainer ratio validation, ingest or assembly.
- Require exactly 10 distinct registered Full Explainer narration profiles. Each resolved video prompt must repeat its `NARRATION_LOCK` without rewriting clip voiceover or project language. Run `python3 scripts/test_narration_profiles.py` after changing theme-linked narration.
- Require plan validation before approval, storyboard validation before direct image2 calls, generate validation before video handoff, and assemble validation before composition.
- For schema 1.5/1.6 full explainers, require a written production-gate report with verdict `PASS` at the matching boundary. `BLOCKED` is a stop condition, not a warning.
- Require each video prompt to replay the manifest's motion lock, camera/opening/closing/forbidden clauses, and every beat's layer-group entry → action → settle fragments.
- When the director contract is active, require its exact lock, arc/reason/hook/ending, at least two framing types per clip, safe cross-clip camera variation, and prompt replay. When the papercraft profile is active, require its exact physics lock, one mechanism per clip, every beat's five-field depth plan, material provenance, and prompt replay. Run `python3 scripts/test_full_explainer_workflow.py` after changing either contract.
- Treat handoff generation, media probing, path mapping, and assembly as deterministic checks. Treat story clarity, visual fidelity, narration, and transition quality as human QA.
- Require a successful direct storyboard inspection report before video handoff and a manifest-bound clip ingest report plus accepted clip statuses before assembly. Re-probe current media and verify report 1.1 size/SHA-256 at the assembly gate.
- Reject missing files, wrong ratios, out-of-tolerance durations, mixed audio presence, broken style signatures, and unresolved blocking defects.

## Resuming interrupted work

- Treat `project.json`, `aroll-project.json`, `broll-pack.json`, `croll-project.json` and their declared downloaded files as the source of truth for their respective tracks.
- Treat handoff files and ingest reports as the source-to-target ledger.
- Treat accepted image2 storyboard files as immutable visual contracts. Never replace the style anchor without regenerating and reapproving the dependent storyboard package.
- Ask the user to reuse the existing Flow project or Gemini conversation when possible.
- Inspect existing local outputs before recommending another generation.
- Never regenerate a clip whose accepted output already exists unless the user asks.
- If the UI changes, ask the user what model, duration, ratio, or price is visibly available; update the manifest and rebuild the packet instead of guessing.

## Resource routing

- Read [aroll-workflow.md](references/aroll-workflow.md) (`references/aroll-workflow.md`) before splitting, prompting, reviewing or assembling A-roll. Use [references/aroll-project-schema.json](references/aroll-project-schema.json) when extending A-roll fields or scripts.
- Read [theme-presets.md](references/theme-presets.md) (`references/theme-presets.md`) before selecting, comparing or applying any track's art direction. Use [assets/theme-presets/registry.json](assets/theme-presets/registry.json); do not invent a registered theme ID or signature.
- Read [broll-template-workflow.md](references/broll-template-workflow.md) (`references/broll-template-workflow.md`) before designing, templating, scaffolding or accepting B-roll. Use the [versioned B-roll schema facade](references/broll-template-schema.json) and its immutable `-1.0`, `-1.1`, and `-1.2` branches when extending B-roll fields or scripts; do not backport 1.2 constraints into historical branches.
- Read [croll-workflow.md](references/croll-workflow.md) (`references/croll-workflow.md`) before designing, prompting, accepting or assembling an anchored portrait or product. Use [references/croll-project-schema.json](references/croll-project-schema.json) when extending C-roll fields or scripts.
- Read [broll-source-notes.md](references/broll-source-notes.md) (`references/broll-source-notes.md`) when auditing provenance, licensing, or why automatic upstream generation code is not bundled.
- Read [director-source-notes.md](references/director-source-notes.md) (`references/director-source-notes.md`) when auditing the director-plan provenance or its intentionally excluded provider automation.
- Read [papercraft-source-notes.md](references/papercraft-source-notes.md) (`references/papercraft-source-notes.md`) before enabling or extending the opt-in diorama profile.
- Use [assets/broll-presets/registry.json](assets/broll-presets/registry.json) before resolving a B-roll style. Do not invent a registered preset ID.
- Read [story-and-style.md](references/story-and-style.md) (`references/story-and-style.md`) when writing the story or style bible.
- Read [motion-and-production-gates.md](references/motion-and-production-gates.md) (`references/motion-and-production-gates.md`) when defining animation or checking readiness before any generation or assembly step.
- Read [topic-style-presets.md](references/topic-style-presets.md) (`references/topic-style-presets.md`) before selecting or resolving topic art direction.
- Read [prompt-contract.md](references/prompt-contract.md) (`references/prompt-contract.md`) when creating or repairing Gemini prompts.
- Read [direct-storyboard-workflow.md](references/direct-storyboard-workflow.md) (`references/direct-storyboard-workflow.md`) before direct storyboard generation.
- Read [image2-storyboard-workflow.md](references/image2-storyboard-workflow.md) (`references/image2-storyboard-workflow.md`) only when the user explicitly requests the legacy manual Google Image 2 fallback.
- Read [manual-generation-workflow.md](references/manual-generation-workflow.md) (`references/manual-generation-workflow.md`) before handing video prompts to the user or ingesting video downloads.
- Read [qa-rubric.md](references/qa-rubric.md) (`references/qa-rubric.md`) before accepting clips or the final video.
- Use [references/project-schema.json](references/project-schema.json) when extending project fields or scripts.
