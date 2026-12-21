# Shared A-roll, B-roll, C-roll and full-explainer themes

Use `assets/theme-presets/registry.json` as the only machine-readable source for current visual themes. All ten themes resolve visual layouts for `a-roll`, `b-roll-template`, `c-roll`, and `full-explainer` in `9:16`, `16:9`, `1:1`, and `3:4`. Each also owns a `distinctiveness` contract: four required visual tokens, neighboring-theme exclusions, palette hierarchy, shape language, rendering rule, typography signature, and an exact `DISTINCTIVENESS_LOCK`. This is art-direction and local validation coverage, not a promise that every external generation UI currently offers every ratio or that ten themes exhaust every subject. Confirm the selected UI's visible ratio and duration before generation; never silently crop an approved package. A theme changes palette, material, composition and safe paper motion; it never replaces a track's identity, anchor, fact, narrative, text or approval contract.

## Registered themes

| Theme ID | Strong fits | Motion character | Full Explainer narration |
| --- | --- | --- | --- |
| `american-retro` | business, sports, consumption, brand stories | punchy cards and print accents | confident, lively, brisk |
| `swiss-modern` | technology, finance, mechanisms, systems | calm modular motion | calm, precise, measured |
| `punk-zine` | opinion, music, youth and counterculture | cut-driven energy; stable shots | direct, skeptical, controlled-fast |
| `soviet-constructivist` | industrial, political and revolutionary history | diagonal paper motion | grave, analytical, steady |
| `wpa-propaganda` | labor, public health, cities and civic topics | calm broad screenprint layers | warm, civic-minded, accessible |
| `70s-groovy` | food, lifestyle, culture and nostalgia | warm rounded paper motion | conversational, playful, relaxed-medium |
| `chinese-ink` | Chinese history, traditional culture and historical technology | restrained routes and ink-line cards | reflective, grounded, unhurried |
| `atomic-age` | science, space, energy and future systems | diagram motion and safe scale pops | curious, rigorous, technically clear |
| `newsprint-editorial` | news, AI, technology and talking-head commentary | tactile article-strip rhythm | evidence-first, conversational |
| `gilded-deco` | luxury, perfume, watches, heritage and premium design | calm foil and frame movement | poised, understated, slow-medium |

## Selection contract

1. If the user specifies an ID, apply it exactly and do not switch themes silently.
2. If the user requests `auto`, infer content domain, era, evidence type and emotional register. Present four materially different candidates when the series has no accepted style yet.
3. Use the same representative A-roll segment, B-roll item, C-roll anchor shot or full-explainer opening frame for a bake-off. Choose and label either `visual-only-partial` or `type-aware`; follow the bake-off evidence contract below. Obtain approval for the small comparison budget before generation, then stop at the style gate.
4. Once a series theme is accepted, reuse it without another bake-off unless the user asks or the subject changes materially.
5. Use theme motifs as evidence carriers. Remove decorative motifs before weakening hierarchy, safe zones, factual clarity, presenter protection or flat-paper motion.

Apply a theme to a copy:

```bash
python3 scripts/apply_theme_preset.py /absolute/path/to/manifest.json \
  --theme newsprint-editorial \
  --output /absolute/path/to/manifest-themed.json
```

For B-roll, the command syncs item palettes to the registered theme. Pass `--preserve-item-palettes` only when the existing semantic colors are intentional and still compatible. For schema 1.6 full explainers, the command makes the registered theme the visual layer and keeps `topic_motifs` / `topic_avoid` as content-specific evidence slots.

## Theme bake-off evidence and text

Text is supported; omission must be an explicit test choice rather than a silent capability downgrade.

- `visual-only-partial` compares material, palette, shape language, composition and story continuity. Set `typography_evaluated: false`. A small 2×2 contact board may be used as a continuity preview, but it is partial evidence and cannot prove typography or complete theme distinctiveness.
- `type-aware` is required when typography is a major discriminator, when two neighboring themes still look similar, or before selecting between `wpa-propaganda` and `70s-groovy`, or between `newsprint-editorial` and `gilded-deco`. Use the same single full-resolution frame for every candidate and the same one short exact title; do not evaluate type inside a tiny multi-panel board.
- For Full Explainer, a type-aware frame uses `adaptive-integrated`, declared `onscreen_text`, `TEXT_LANGUAGE_RESOLVED`, `TEXT_FIDELITY_LOCK`, and `TEXT_CONTRACT_PRECEDENCE`. For A-roll, B-roll and C-roll, keep generated media text-free, preserve the exact string/timing in `post_text`, and add it through an editor according to the theme's `typography_signature`. The current A/B/C assemblers restore/discard audio and concatenate media; they do not typeset `post_text` themselves.
- Score visual tokens and typography separately. A frame that passes story continuity but misses its required visual tokens is not a theme pass. A malformed exact string is a text failure, not evidence that text is unsupported.
- Every comparison prompt must carry its registered `DISTINCTIVENESS_LOCK`, visibly express at least three required tokens in a full frame (two for presenter- or anchor-constrained A/C-roll), and exclude the registered neighboring-theme tokens.

## Theme and track lock rule

Every A-roll prompt must carry:

```text
VOX_CORE_LOCK:vox-editorial-core-v1
THEME_LOCK:[theme-id]
DISTINCTIVENESS_LOCK:[theme-id]-v1
PRESENTER_LOCK:photographic-paper-cutout-v1
```

Every B-roll still and video prompt must carry:

```text
VOX_CORE_LOCK:vox-editorial-core-v1
BROLL_STYLE_LOCK:halftone-paper-collage-assembly-v1
THEME_LOCK:[theme-id]
DISTINCTIVENESS_LOCK:[theme-id]-v1
```

Every C-roll portrait keyframe/video prompt must carry:

```text
VOX_CORE_LOCK:vox-editorial-core-v1
THEME_LOCK:[theme-id]
DISTINCTIVENESS_LOCK:[theme-id]-v1
CROLL_ANCHOR_LOCK:portrait-photo-anchor-v1
CROLL_FREEZE_LOCK:portrait-photo-anchor-v1  # video only
```

Product C-roll replaces the two portrait IDs with `product-photo-anchor-v1`. The anchor and freeze locks always outrank theme texture or motion.

Every schema 1.6 full-explainer storyboard and video prompt must carry:

```text
STYLE_LOCK:vox-editorial-core-v1--[theme-id]
VOX_CORE_LOCK:vox-editorial-core-v1
THEME_LOCK:[theme-id]
DISTINCTIVENESS_LOCK:[theme-id]-v1
MOTION_CONTRACT_LOCK:vox-paper-motion-v1  # video only
```

Reject a prompt when its embedded theme fields differ from the registry, when it drops the distinctiveness lock, or when it imports a required token from a declared neighboring theme. Use generic typography descriptions; do not request proprietary fonts, copied posters, existing brand layouts or exact trade dress.

For schema 1.6 full explainers, the registered typography policy supplies visual character only. `TEXT_CONTRACT_PRECEDENCE:declared-exact-text-v1` lets explicitly approved opening/closing `onscreen_text` override a generic theme phrase that otherwise sends Chinese, figures, or labels to post. All undeclared text, subtitles, long copy, and ungenerated middle-beat text remain deterministic post typography.

Each theme also owns one `narration_profile`. `apply_theme_preset.py` resolves it into `style.narration_profile_id`, `style.narration_prompt_signature`, and `style.narrator`; every schema 1.6 video prompt repeats the exact `NARRATION_LOCK`. The profile controls tone, pace, cadence, emphasis and delivery anti-patterns only. It must preserve the approved voiceover, factual wording and project language. A-roll retains source audio, while B-roll and C-roll stay silent unless a parent edit deliberately adopts the profile.
