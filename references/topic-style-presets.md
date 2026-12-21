# Topic adapters and legacy full-explainer presets

Schema 1.6 full explainers use one of the same ten shared themes as A-roll, B-roll and C-roll. Machine-readable files in `assets/style-presets/registry.json` remain full visual presets for schema 1.4/1.5 compatibility; on schema 1.6, `scripts/apply_style_preset.py` treats them only as optional topic-content adapters and preserves the registered theme's palette, materials, composition, typography and motion.

```bash
python3 scripts/apply_style_preset.py PROJECT.json \
  --preset retro-pop-comic-editorial-collage-v1 \
  --aspect-ratio 16:9 \
  --output PROJECT-retro-16x9.json
```

## Layer rule

For schema 1.6, keep `vox-editorial-core-v1` unchanged, select exactly one registered shared theme, then fill `topic_motifs` and `topic_avoid` from the brief. Use an optional built-in topic adapter only when its evidence vocabulary is helpful. The shared theme remains the visual authority.

For legacy schema 1.4/1.5, keep the previous two-layer behavior: Vox core plus one topic preset resolved into the flat style fields.

The topic layer may change:

- palette and accent colors
- source-image language: archive scan, ink drawing, scientific plate, product cutaway, satellite map, or portrait dossier
- paper, print, diagram, and evidence-object motifs
- one recurring visual metaphor appropriate to the subject

The topic layer must not change:

- claim-first explanatory structure
- asymmetric editorial hierarchy and protected negative space
- tactile cutouts, limited palette, restrained print texture, and consistent shadows/keylines
- evidence-bearing maps, charts, arrows, timelines, labels, or diagrams
- flat overhead staging, restrained 2.5D parallax, and paper-motion transitions
- adaptive exact per-beat typography for content-bearing headlines, dates, numbers, labels, comparisons, and CTA

## Selection method

1. Identify the content domain, era, evidence type, and emotional register.
2. Choose the preset whose visual evidence objects best explain the claim, not the one with the most decorative resemblance.
3. For a mixed topic, choose one dominant preset and borrow at most one motif from a secondary preset.
4. Keep `topic_selection_mode: auto-from-brief` and record the inferred choice in `topic_style_id`, `topic_selection_reason`, `topic_motifs`, and `topic_avoid`.
5. On schema 1.6, keep `style_id` as `vox-editorial-core-v1--[theme_id]`; store an optional machine-readable adapter in `topic_adapter_id` without creating another visual lock.
6. On legacy schema 1.4/1.5, set `style_id` to `vox-editorial-core-v1--[topic_style_id]` and update the legacy three signatures.

## Preset router

| Topic | `topic_style_id` | Topic layer |
| --- | --- | --- |
| Chinese history, Silk Road, dynasties, traditional culture | `neo-chinese-historical-editorial-collage-v1` | Cinnabar, ochre, indigo, warm cream; ink-line figures; scrolls, seals, route maps, architecture and artifact fragments; fibrous paper and restrained woodblock texture |
| World history, empires, war, geopolitics | `archival-atlas-dossier-v1` | Faded atlas colors, black, parchment and signal red; engravings, documents, borders, stamps, routes and dated evidence; archival dossier texture |
| Science, medicine, biology, psychology | `scientific-atlas-lab-notebook-v1` | Off-white, cobalt, specimen green and warning orange; scientific plates, cross-sections, measured diagrams, microscopy and notebook marks |
| Technology, AI, internet, infrastructure | `digital-systems-blueprint-v1` | Graphite, electric blue, cyan and warm paper; node graphs, interface fragments, circuit paths, server maps and modular system diagrams |
| Economy, business, markets, policy | `financial-newsroom-dossier-v1` | Newsprint cream, black, forest green and signal red; ledgers, receipts, price cards, charts, flows, newspaper columns and institutional documents |
| Climate, nature, geography, energy | `field-guide-topographic-v1` | Kraft cream, moss, ocean blue and safety orange; field-guide specimens, contour maps, satellite fragments, weather arrows and resource flows |
| Biography, social movements, human stories | `archival-biography-dossier-v1` | Warm monochrome, charcoal and one identity accent; portrait cutouts, letters, timelines, locations, personal artifacts and documentary captions |
| Space, astronomy, future systems | `orbital-blueprint-editorial-v1` | Deep navy, cream, ultraviolet and safety orange; orbital paths, star charts, engineering cutaways, mission patches and scale diagrams |
| Products, consumer behavior, design explainers | `product-cutaway-editorial-v1` | Brand-aware but limited palette; clean product cutouts, exploded views, usage sequences, comparison cards and material samples |
| Art, philosophy, media, cultural ideas | `museum-catalog-essay-v1` | Gallery cream, charcoal and two artwork-derived accents; catalog crops, marginalia, frames, quotations-as-shapes, visual comparisons and annotated details |
| Ranked lists, pop-culture explainers, fast vertical knowledge video | `retro-pop-comic-editorial-collage-v1` | Saturated chapter color fields, cream newsprint, black and signal red; torn headline cards, bold comic keylines, halftone cutouts, masking tape, geometric bursts, evidence objects and rapid magazine-page transitions |
| General knowledge without a dominant domain | `general-knowledge-editorial-v1` | Warm neutral paper, black, cobalt and orange; maps, document fragments, diagram cards and a single claim-specific visual metaphor |

## Retro pop-comic editorial preset details

For `retro-pop-comic-editorial-collage-v1` use:

- `topic_motifs`: oversized torn-paper headline cards, cream/white keylined evidence cutouts, Ben-Day halftone fields, newspaper scraps, masking tape, zigzags, triangles, starbursts, comic hands and directional arrows
- palette: keep black, warm cream, signal red and mustard as recurring anchors; assign one saturated chapter field such as olive, emerald, tan-rose, royal blue or graphite gray
- materials: torn matte paper, coarse newsprint, screen-print ink, restrained photocopy grain and flat photographic cutouts
- subject treatment: isolated evidence objects or figures with thick black contour and a second cream keyline; combine photography and illustration without photorealistic lighting
- composition: vertical asymmetric magazine cover with one dominant headline, one evidence object and two to four supporting accents; maintain a clear 10% safe area
- motion: paper cards snap or slide, objects pop in, 2.5D push-in, halftone wipes, short holds and decisive collage cuts every roughly three to five seconds
- `topic_avoid`: exact copied title layouts, brand marks, proprietary typefaces, recognizable logos, clean corporate minimalism, cinematic depth of field, glossy 3D, pastel watercolor, dense microtext

Use original topic content and compositions. Match the reference grammar, not its specific words, brands, ranked items or exact frames.

## Chinese-history preset details

For `neo-chinese-historical-editorial-collage-v1` use:

- `topic_motifs`: route-map threads, ink-line historical figures, caravan or artifact cutouts, scroll fragments, architectural silhouettes, seals used as non-text shapes
- palette: cinnabar red, mineral ochre, indigo, warm cream, charcoal ink
- materials: fibrous xuan-like paper, torn archival edges, restrained woodblock grain, newspaper or document strips where historically appropriate
- subject treatment: black or sepia ink-line subjects with one consistent warm-cream keyline; artifacts may use rights-cleared photographic cutouts
- composition: contemporary asymmetric magazine hierarchy, never a traditional scroll-painting panorama
- `topic_avoid`: generic dragon/phoenix decoration, gold-heavy “guochao,” imperial-luxury poster styling, fantasy wuxia lighting, indiscriminate calligraphy, fake readable Chinese text

This is a new-Chinese historical editorial collage inside a Vox explanatory system. It is not a standalone “Chinese style” that replaces the information design.

## Conflict rule

When topic flavor conflicts with clarity, keep the Vox core. Simplify motifs before changing hierarchy, diagram logic, safe zones, motion grammar, or text policy.
