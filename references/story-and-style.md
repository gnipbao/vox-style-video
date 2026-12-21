# Story and style system

## Format profiles

Choose the format before writing beats or generating images. Never crop one approved storyboard package into the other orientation.

| Profile | Manifest values | Composition rule | Common use |
| --- | --- | --- | --- |
| Vertical | `orientation: vertical`, `aspect_ratio: 9:16`, `1080×1920` target | One dominant subject, stacked depth, top/bottom text-safe zones | Reels, Shorts, Douyin, Xiaohongshu |
| Horizontal | `orientation: horizontal`, `aspect_ratio: 16:9`, `1920×1080` target | Left-to-right editorial flow, wider scene groups, lower-third text-safe zone | YouTube, Bilibili, presentations |

Generate image2 storyboards directly in the delivery ratio. Recompose the same idea when both ratios are requested; do not center-crop because that breaks negative space, reading order, and title placement.

## Narrative default

For Google Flow with Gemini Omni Flash, build a 30-second explanation as three 10-second clips. Omni Flash generation lengths are 4, 6, 8, or 10 seconds. For direct Gemini compatibility mode, retain the 27-second structure of three 9-second clips.

| Clip | Purpose | Recommended beats |
| --- | --- | --- |
| 01 | Hook and problem | Pattern break; concrete consequence; open question |
| 02 | Mechanism and turn | Cause-and-effect diagram; key insight; solution reveal |
| 03 | Proof and action | Product/example; result; specific CTA or closing thought |

Make the first frame understandable without audio. Land the central claim by the end of clip 2. Use one main idea per clip and two or three visual beats per clip.

For Chinese narration, target roughly 90–120 Chinese characters across 30 seconds, then test the actual read. For English, target roughly 60–75 words. Scale down slightly for the 27-second compatibility mode. Prefer clarity over filling every second.

## Director plan

New schema 1.6 templates activate `DIRECTOR_PLAN_LOCK:vox-director-plan-v1`. Before writing storyboard prompts, choose one arc and record why it fits the claim:

- `hook_payoff`: promise a concrete result, then pay it off
- `how_it_works`: reveal a mechanism step by step
- `myth_buster`: show a common belief, then replace it with evidence
- `timeline`: explain change through ordered events
- `pas`: problem → agitation → solution
- `bab`: before → after → bridge
- `man_in_hole`: setback → struggle → recovery

Declare one hook type (`pattern_interrupt`, `surprising_stat`, `direct_question`, `mistake_callout`, or `outcome_tease`) and one ending (`hard_cut`, `quick_cta`, or `loop_close`). Give every beat one coverage label: `system-wide`, `subject`, or `detail`. A ten-second clip must normally use at least two labels; a multi-clip sequence must normally use at least two safe camera policies. Record a concrete exception when repetition is intentional. The director layer selects story and coverage; it never loosens the existing camera or motion safety contract.

## Claim discipline

- Separate verified facts from creative framing.
- Require a source or user confirmation for statistics, comparisons, medical, financial, legal, and performance claims.
- Keep uncertainty visible in the script when evidence is incomplete.
- Put qualifications and disclaimers into deterministic post typography rather than generated scenery.

## Vox editorial core

Keep this explanatory grammar across every topic:

- one clear claim, one visual idea per beat, and evidence-bearing graphics
- asymmetric editorial grids and generous negative space
- tactile paper cutouts, restrained print texture, consistent keylines, and shallow directional shadows
- labels, arrows, maps, charts, timelines, and diagrammatic relationships
- shallow 2.5D parallax and stop-motion-like movement
- one neutral paper tone, two topic colors, and one high-contrast accent
- adaptive per-beat typography with exact-language locks for content-bearing headlines, dates, numbers, labels, comparisons, and CTA

Avoid exact replication of Vox branding. Use original or rights-cleared assets, fonts, textures, and illustrations.

## Shared theme and topic evidence

For schema 1.6, lock the Vox core and select exactly one of the ten registered shared themes from [theme-presets.md](theme-presets.md). Let the theme control palette, materials, composition, typography policy and safe paper motion. Fill `topic_motifs` and `topic_avoid` with evidence objects and one recurring explanatory metaphor from the brief; they do not create a competing visual style.

Use one registered theme per video. A mixed topic may borrow one evidence motif from an optional adapter in [topic-style-presets.md](topic-style-presets.md), but must still resolve to one `theme_id`. Legacy schema 1.4/1.5 projects may retain their accepted topic preset.

## Motion grammar

Select four to six recurring motions for the whole video:

- paper tear reveal
- card or label slide
- arrow draw-on
- number impact
- photo cutout push-in
- diagram expansion
- page turn
- paper pieces rearranging into a new composition

Reserve the largest visual event for the script’s key word or central revelation. End every clip with either a stable bridge composition or an intentional editorial cut.

For schema 1.5/1.6, do not stop at selecting motion verbs. Encode one clip-level `motion_contract` and one beat-level `motion` object as specified in [motion-and-production-gates.md](motion-and-production-gates.md). The required rhythm is layer-group entry → one evidence-bearing action → visible settle. Generic slow zoom, perpetual drift, full-frame fade-in, object morphing, and invented layers are named failures rather than acceptable filler motion.

When the user explicitly selects `papercraft-diorama-stop-motion-v1`, add one declared hinge, pull-tab, slider, or rotating-disc mechanism per clip. Give each beat a foreground occluder, midground knowledge object, supporting background, far-background paper field, and shadow interaction. Use deliberate stepped movement, one readable pause, at most one restrained micro-rebound, then press flat and settle. This is a production profile layered over the registered theme; it does not choose palette, typography, or paper aging.

## Continuity bible

Lock these values before generation:

- palette and paper base color
- shadow direction and depth
- halftone scale
- outline thickness
- lens/framing convention
- camera movement intensity
- narrator language, gender/presentation, pace, and tone
- product depiction rules
- transition family
- material provenance: which selected-theme or accepted-anchor paper stock, aging, grain, wrinkles, and stains are allowed

Store the bible as the schema 1.6 `style` object. Keep `core_style_id` fixed at `vox-editorial-core-v1`, select one registered theme, and set the composite id to `vox-editorial-core-v1--[theme-id]`. Copy the composite, core and theme signatures plus the same literal registry fields into image2 and Omni prompts. The first accepted image2 still is the master style anchor; do not let a later still or video override it. Schema 1.4/1.5 projects remain compatible with their existing topic-style locks.

## Reference-video style extraction

When the user supplies a reference video, run `review_clip.py` to produce a six-frame contact sheet and record only reproducible visual tokens:

- background color families and paper materials
- subject source type: photo, ink drawing, flat illustration, archival scan
- cutout border color/thickness and shadow direction
- grain, halftone, tape, torn-edge, and print artifacts
- editorial grid, safe zones, and title-card placement
- recurring accents and motion grammar

Use the tokens as inspiration, not as a request to copy logos, exact frames, proprietary fonts, or trade dress.

For the supplied Chinese-history example, select `neo-chinese-historical-editorial-collage-v1` from [topic-style-presets.md](topic-style-presets.md). Use exact integrated Chinese titles and route labels where they clarify the evidence; use English or paired bilingual text only when requested or when the brief is genuinely bilingual.

Carry the bible in every clip prompt. For clips 2 and 3, explicitly continue the established system and attach the previous bridge frame only when the next shot should visually continue it.

## Text policy

Use `adaptive-integrated` for new full explainers. Decide text from the explanatory function of each beat:

- integrate short exact product or company names, dates, prices, percentages, measurements, statistics, labels, comparisons, and calls to action when they materially improve comprehension
- keep a beat visual-only when imagery and diagram relationships already carry the meaning; prohibit invented lettering instead of adding an empty card
- keep automatic subtitles, long legal copy, citations, accessibility layers, and dense qualifications in deterministic post-production
- prefer one headline or at most three short labels per frame; split overloaded wording across beats
