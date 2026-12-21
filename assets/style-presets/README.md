# Built-in Vox style presets

`registry.json` is the machine-readable preset registry. Presets modify the topic art-direction layer while preserving `vox-editorial-core-v1`.

Built-ins:

- `neo-chinese-historical-editorial-collage-v1` — original new-Chinese history preset; retained independently.
- `retro-pop-comic-editorial-collage-v1` — high-saturation retro magazine / American-comic editorial collage.

Both presets support:

- vertical `9:16` at 1080×1920;
- horizontal `16:9` at 1920×1080;
- one reference pack per video clip;
- exactly two generated frame roles per new pack: `opening`, `closing`; middle beats remain motion-contract instructions;
- `adaptive-integrated` text mode with explicit per-beat text decisions.

Apply a preset without overwriting the source project:

```bash
python3 scripts/apply_style_preset.py /path/to/project.json \
  --preset retro-pop-comic-editorial-collage-v1 \
  --aspect-ratio 9:16 \
  --output /path/to/project-retro-9x16.json
```

Use `--text-mode adaptive-integrated`. Add exact `onscreen_text` plus `text_layout` only to beats that benefit from a headline, date, number, label, comparison, or CTA; at least one beat must carry text.
