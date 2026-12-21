# image2 storyboard + Gemini Omni prompt contract

## Style and production locks

Schema 1.3+ projects use an immutable Vox core, one selected topic layer, and their resolved composite style. Start every image2 storyboard prompt and every Omni video prompt with these exact lines in this order:

```text
[STYLE.PROMPT_SIGNATURE]
[STYLE.CORE_PROMPT_SIGNATURE]
[STYLE.TOPIC_PROMPT_SIGNATURE]
```

Then repeat the core invariants, topic motifs/avoids, and the same resolved palette, paper, halftone, subject treatment, composition, shadow, and typography policy from `project.style`. Do not paraphrase those fields between stages. Schema 1.2 projects retain their single composite signature for backward compatibility.

Schema 1.6 replaces the legacy topic signature with the selected registered `THEME_LOCK` and adds its exact `NARRATION_LOCK` to video prompts. New schema 1.6 templates also repeat `DIRECTOR_PLAN_LOCK:vox-director-plan-v1`; every prompt records the chosen arc/reason/hook/ending and the applicable beat framing. When the optional papercraft profile is active, both storyboard and video prompts repeat `PAPERCRAFT_PHYSICS_LOCK:papercraft-diorama-stop-motion-v1`, and video prompts replay the clip mechanism plus every beat's four-plane depth and shadow plan.

The first accepted image2 storyboard frame becomes `storyboard.style_anchor_image`. Pass it in `referenced_image_paths` for every later direct storyboard request. New projects use `first-last`: upload exactly the matching clip's accepted opening frame followed by its accepted closing frame, with no middle still and no extra global-anchor upload. The middle beat remains in the motion contract. Legacy `anchor-plus-beats`, `three-frame`, and `three-frame-integrated` projects retain their existing attachment rules. The video prompt describes motion and narration but does not invent a new art direction.

## image2 storyboard prompt

Use `scripts/scaffold_storyboard_prompts.py` to create one prompt for the opening beat and one for the closing beat of each clip. The generated prompt must contain:

- exactly one still image, never a contact sheet or video
- the project orientation, aspect ratio, target resolution, and 10% safe area
- one narration anchor and one frozen visual moment
- the literal Vox core, topic layer, resolved style block, and all three prompt signatures
- the accepted master style anchor for every frame after the first
- active `adaptive-integrated` mode: resolve the requested or inferred language, then render only the short exact strings declared for content-bearing beats
- visual-only beats: use `TEXT_POLICY_LOCK:visual-only-beat` and prohibit invented text without creating an empty placeholder card

Generate and accept all image2 frames before submitting an Omni video request. If a still drifts, repair that still only; do not compensate by changing the video prompt.

## Adaptive exact Chinese, English, and bilingual mode

Use this for every new full explainer. Typography is a boundary-keyframe content decision, not a project-wide on/off switch.

- Set `storyboard.text_mode` to `adaptive-integrated`.
- Set `storyboard.text_language` to the explicit `zh-CN`, `en-US`, or `zh-CN+en-US` request. Otherwise use `auto`, resolving from `project.language` before content signals.
- Put one or more short exact strings in an opening or closing beat's `onscreen_text` and define `text_layout` when a headline, date, statistic, named label, comparison, or CTA improves comprehension. Omit both fields when the visual is self-explanatory. Do not put integrated image text on an ungenerated middle beat; move it to a boundary frame, split the clip, or use deterministic post text. At least one generated boundary beat in a new project must contain text.
- Repeat `TEXT_CONTRACT_PRECEDENCE:declared-exact-text-v1` in storyboard and video prompts. For declared `onscreen_text`, this beat-level contract overrides a shared theme's generic “render Chinese/figures/labels in post” phrase; the theme controls the type's visual character only. Undeclared text, subtitles, long copy, and middle-beat text remain deterministic post typography.
- For bilingual mode, use an object with paired `zh-CN` and `en-US` strings of equal count.
- Prefer one headline or at most three short labels per frame. Large type and short strings are more reliable than subtitle-length copy.
- For Chinese, preserve exact Simplified Chinese glyph count, punctuation, orientation, and line breaks.
- For English, preserve spelling, capitalization, punctuation, word spacing, and line breaks.
- For bilingual text, pair each Chinese line with its approved English line on the same card. Keep Chinese primary and English secondary; never translate, swap, merge, or duplicate the two languages.
- Tell Omni Flash to preserve the approved pixels of the opening and closing reference frames. Text cards may translate as rigid paper objects but their Han glyphs and Latin letters must not morph, redraw, dissolve, mirror, or regenerate.
- If exact glyphs cannot be produced, accept a blank designated card rather than malformed substitute text.

Every active image prompt contains `TEXT_LANGUAGE_RESOLVED:<language>`. A text-bearing beat also contains `TEXT_FIDELITY_LOCK:<language>`; a visual-only beat contains `TEXT_POLICY_LOCK:visual-only-beat`. A clip with approved text contains `TEXT_PRESERVATION_LOCK:<language>` and an exact, ordered per-beat ledger; a clip without it contains `TEXT_POLICY_LOCK:visual-only-clip`. The approval packet records the requested and resolved language plus each beat's text decision. Storyboard exact-text blocks, video ledgers, structured contract labels, lock namespaces, and the single narration section are replayed as unique values. With `canonical-exact-v1`, the entire generated prompt is the contract: missing, altered, duplicated, prefixed, suffixed, Markdown-wrapped, or plain appended instructions fail closed. Refine the manifest, then regenerate the prompt.

`integrated-exact` is a legacy all-beats-text alias. `post-deterministic` is retired for new work and is valid only as a compatibility snapshot when every existing storyboard frame is already accepted.

Example bilingual beat:

```json
{
  "onscreen_text": {
    "zh-CN": ["从旅行箱出发", "重写旅行"],
    "en-US": ["BUILT FOR TRAVEL", "REDEFINING TRAVEL"]
  },
  "text_layout": "two paired torn-paper cards; Chinese primary, English directly below at 60% size"
}
```

## Global prompt rules

- Describe what is visible with positive language.
- State duration, aspect ratio, format, narrator, and style in the opening paragraph.
- Start with the exact `STYLE_LOCK`, `VOX_CORE_LOCK`, and `TOPIC_STYLE_LOCK` signatures used by the matching image2 storyboard prompts.
- Quote narration exactly.
- Anchor each visual event to an exact phrase or word.
- Define the first frame, each beat, and the final bridge frame.
- Preserve the product reference faithfully when one is uploaded.
- Integrate approved short exact text on the beats that need it; never allow unapproved variation or invented lettering.
- Use one visual action at a time; avoid overloaded sentences.
- In Google Flow, set duration, orientation, model, and output count in the visible generation settings as well as stating them in the prompt. Omni Flash accepts 4, 6, 8, or 10 seconds.
- Use the standard Flow prompt box for deterministic clip generation. Turn on Flow Agent only when the approved plan specifically calls for agentic variations or asset organization.
- Name the two attached image2 frames and describe their roles: opening composition and closing composition. Describe the middle beat only through its motion contract.
- For schema 1.5/1.6, generate video prompts with `scripts/scaffold_video_prompts.py`. Every prompt must include `MOTION_CONTRACT_LOCK:vox-paper-motion-v1`, the clip opening and closing states, the camera policy, maximum simultaneous actions, forbidden motion, and each beat's layer-group entry → action → settle sequence. Schema 1.6 prompts must also contain the exact registered `THEME_LOCK`.
- Replay the registered theme's complete negative rules and the material-provenance lock. Preserve declared aged/newsprint stock when approved; do not introduce undeclared kraft, yellowing, dirt, stains, heavy wrinkles, or generic distress.
- Treat a storyboard frame as a composition target, not permission to fade in the completed frame. The animation must visibly assemble or transform the declared layer group and then settle.

## Clip 1 template

```text
[STYLE.PROMPT_SIGNATURE]
[STYLE.CORE_PROMPT_SIGNATURE]
[STYLE.TOPIC_PROMPT_SIGNATURE]
[MOTION_CONTRACT_LOCK:vox-paper-motion-v1]

Create a [DURATION]-second [ASPECT_RATIO] faceless editorial paper-collage explainer video with synchronized narration in [LANGUAGE]. The visual world uses [PALETTE], [PAPER MATERIALS], [HALFTONE/OUTLINE RULES], and [SHADOW RULES]. It feels tactile, editorial, diagrammatic, and original.

Keep the approved Vox editorial core unchanged. Apply [TOPIC_STYLE_ID] only through its approved palette, evidence objects, source-image language, materials, and recurring visual metaphor.

The attached image2 storyboard frames are the approved visual contract. Match their palette, paper materials, subject cutout treatment, outline thickness, grain scale, shadow direction, composition density, and negative space. Animate between them without restyling.

The narrator is [VOICE DESCRIPTION] and says exactly: “[VERBATIM VOICEOVER]”

The frame stays focused on paper cutouts, diagrams, approved labels, arrows, product imagery, and editorial compositions. Preserve only the exact per-beat text declared in the storyboard contract; never invent captions or pseudo-lettering.

Follow this exact timeline:

[00:00–00:XX] On the phrase “[ANCHOR]”, [LAYER GROUP] enters by [ENTRY], performs [ONE ACTION], then [SETTLE].
[00:XX–00:XX] On the phrase “[ANCHOR]”, [LAYER GROUP] enters by [ENTRY], performs [ONE ACTION], then [SETTLE].
[00:XX–00:[DURATION]] On the phrase “[ANCHOR]”, [LAYER GROUP] enters by [ENTRY], performs [ONE ACTION], then settles into [EXACT FINAL FRAME].

Camera policy: [LOCKED-OVERHEAD / RESTRAINED-PARALLAX / SINGLE-AXIS-PUSH / STATIC].
Opening state: [EXACT APPROVED OPENING COMPOSITION].
Closing state: [EXACT APPROVED BRIDGE OR CLOSE].
Forbidden motion: [AT LEAST THREE NAMED FAILURES].
End on this bridge composition: [EXACT FINAL FRAME]. Hold it cleanly for [CLOSING_HOLD_SECONDS] seconds.
```

## Continuation template

```text
[STYLE.PROMPT_SIGNATURE]
[STYLE.CORE_PROMPT_SIGNATURE]
[STYLE.TOPIC_PROMPT_SIGNATURE]
[MOTION_CONTRACT_LOCK:vox-paper-motion-v1]

Continue the exact editorial paper-collage visual system and narrator established in the previous video: identical palette, paper grain, halftone scale, shadow direction, motion energy, voice character, language, and delivery pace. Use the uploaded bridge frame as the opening composition and evolve it into the next act.

The attached opening and closing image2 storyboard frames are the approved boundary targets. Preserve their art direction exactly, interpolate the declared middle motion without inventing a new style, and use the prior bridge frame only for temporal continuity.

Create a [DURATION]-second [ASPECT_RATIO] continuation. The narrator says exactly: “[VERBATIM VOICEOVER]”

Follow this exact timeline:

[BEATS]

End on this bridge or closing composition: [EXACT FINAL FRAME]. Hold it cleanly through the final frames.
```

## Product fidelity block

Add this when a product reference is uploaded:

```text
The uploaded product image is the identity reference. Preserve its silhouette, proportions, materials, interface layout, colors, logo placement, and distinctive details consistently. Present it as a clean paper-cut photographic element integrated into the collage world.
```

## Native voice continuity block

```text
Use the same narrator established earlier in this conversation: the same vocal identity, accent, age impression, tone, pace, and recording character. Deliver the line as one natural continuation of the previous clip.
```

Use native voice as final only after review. If it drifts, retain the visuals and replace the full narration in post.

## Minimal repair prompts

### Preserve everything except one defect

```text
Keep the accepted composition, timing, paper-collage style, camera movement, product appearance, and narration exactly as they are. Correct only this issue: [DEFECT]. The corrected result is: [POSITIVE TARGET STATE].
```

### Voice drift

```text
Keep the visuals and timing exactly as generated. Restyle the narration to match the narrator from the previous accepted clip: [VOICE ANCHOR]. The spoken words remain exactly: “[VERBATIM VOICEOVER]”
```

### Product drift

```text
Keep the timing, layout, motion, and narration exactly as generated. Restore the product to the uploaded identity reference, matching its silhouette, proportions, colors, interface, logo placement, and distinctive details throughout every frame.
```

### Unwanted generated text

```text
Keep the composition, imagery, motion, and narration exactly as generated. Replace the unintended lettering with clean paper texture and intentional open space reserved for typography in post.
```

### Broken bridge frame

```text
Keep the full video unchanged until the final beat. During the final [SECONDS] seconds, settle into this exact bridge composition: [DESCRIPTION]. Hold it stable through the last frame.
```
