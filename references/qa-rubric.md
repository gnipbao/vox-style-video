# QA rubric

## Blocking defects

Reject or repair a clip when any of these occur:

- wrong product, logo, interface, statistic, or material claim
- missing or materially changed narration
- clip exceeds 10 seconds
- unusable corruption, black frames, frozen output, or broken download
- unreadable generated text presented as an exact product name, number, claim, or CTA
- unauthorized identity, copyrighted asset, or exact brand imitation
- transition prevents the next clip from beginning coherently
- motion skips the approved layer-group construction, introduces unapproved objects, or violates the declared camera policy
- an active director plan's intended system-wide/subject/detail coverage is materially replaced by repetitive or contradictory framing
- an active papercraft profile loses its foreground/midground/background/far-background separation, hides the knowledge object, uses an undeclared mechanism, floats without contact, or fails to settle and lock
- paper stock, aging, yellowing, grain, wrinkles, dirt, stains, or distress drift outside the selected registered theme and accepted storyboard material provenance
- more visible actions occur simultaneously than `motion_contract.max_simultaneous_actions`
- closing state is unstable or is not held for `motion_contract.closing_hold_seconds`
- video orientation or framing does not match the approved 9:16, 16:9, 1:1, or 3:4 package
- video materially restyles the accepted image2 anchor or storyboard frames
- downloaded filename, clip ID, duration, or aspect ratio does not match the manual handoff manifest

## image2 storyboard checks

For every text-bearing `adaptive-integrated` beat, inspect each declared string at original resolution. Chinese must preserve each Han glyph; English must preserve spelling, capitalization, spacing, and punctuation; bilingual cards must preserve pair order and language hierarchy. Any malformed, mirrored, translated, swapped, duplicated, or invented character is a blocking defect. For a visual-only beat, any readable generated text is a defect. `integrated-exact` follows the same glyph checks on every beat; `post-deterministic` is evaluated only as a frozen legacy package.

- one accepted still exists for every beat
- every still uses the project delivery ratio and safe area
- the first accepted still is preserved as the master style anchor
- palette, paper, grain, halftone, cutout keyline, shadow, and composition density remain consistent
- a schema 1.6 Omni prompt contains the same composite `STYLE_LOCK`, immutable `VOX_CORE_LOCK`, and selected registered `THEME_LOCK`; legacy schema 1.4/1.5 may retain `TOPIC_STYLE_LOCK`
- an active director plan repeats `DIRECTOR_PLAN_LOCK:vox-director-plan-v1` and the frame visibly supports its declared beat framing
- an active papercraft frame repeats `PAPERCRAFT_PHYSICS_LOCK:papercraft-diorama-stop-motion-v1`, keeps the declared four planes readable, and uses shadows to explain contact rather than decorative depth
- topic evidence motifs support the explanation without weakening the registered theme, Vox hierarchy, information graphics, negative space, or paper-motion grammar
- every content-bearing beat follows its approved exact-text or visual-only contract

## C-roll anchor checks

- Portrait: compare the source photo, accepted keyframe, and first/middle/last video frames for identity, face, skin, hair, features, expression and eye-line; all must remain photographic and unchanged.
- Portrait: verify all new poses occur below the neck and the declared wardrobe remains exact.
- Product: compare silhouette, proportions, material, reflections, construction and every declared label glyph at original resolution.
- Reject relighting, beautification, face animation, product rotation, label translation, glyph repair, liquid simulation, anchor warping or background-anchor fusion.
- Require the exact `CROLL_ANCHOR_LOCK` in keyframe prompts and both `CROLL_ANCHOR_LOCK` and `CROLL_FREEZE_LOCK` in video prompts.
- Treat a generated contact sheet as review evidence only; a human acceptance decision remains required.

## Clip score

Require a successful technical ingest report before visual scoring. The report proves file identity, dimensions, duration tolerance, and audio-presence consistency; it does not prove narrative or visual acceptance.

Score each category from 0 to 2.

| Category | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Narrative | Beat is missing or unclear | Meaning is present but weak | Beat lands immediately |
| Product/fact fidelity | Incorrect | Minor drift | Accurate and stable |
| Style | Off-system | Mostly consistent | Matches the accepted image2 style anchor and beat frames |
| Motion | Violates the motion contract, skips construction, or is chaotic | Contract is recognizable but timing or settle is weak | Every beat visibly follows entry → one action → settle and respects camera/concurrency limits |
| Composition | Unusable | Crowded, generic, or contradicts declared coverage/depth | Clear editorial hierarchy that follows active director framing and papercraft planes |
| Narration | Wrong words/voice | Minor pacing or voice drift | Exact and consistent |
| Bridge/ending | Cannot connect | Connects with adjustment | Clean intentional handoff |
| Technical | Invalid media | Minor issue | Correct duration and playback |

Require no blocking defect and at least 13/16 to accept a clip. The user may knowingly accept a lower score after the defect is described.

## Final-video checks

- clips appear in approved order
- every assembled clip maps to its manifest ID through `video-ingest-report.json`
- total duration matches the project target within one second
- one narration strategy is used consistently
- loudness and room tone do not jump at boundaries
- exact typography and subtitles are readable on a phone-sized preview
- product and brand colors remain stable
- no accidental duplicate frames or blank gaps appear at joins
- final CTA or closing thought has enough hold time to read
- every bridge and final close matches its declared closing state and minimum hold
- sources, qualifications, and legal copy are present when required
- final file plays from beginning to end and uses the intended aspect ratio
- final dimensions follow the selected profile: 9:16, 16:9, 1:1, or 3:4

## Repair report

For each failed check, record:

- clip ID and time range
- observed defect
- severity: blocking, major, or minor
- smallest corrective action
- whether the action consumes a new Gemini generation
- whether user approval is required
