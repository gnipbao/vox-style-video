# Sources and licensing boundaries

The project's original work is licensed under the [MIT License](https://github.com/gnipbao/vox-style-video/blob/main/LICENSE). Third-party materials remain subject to their respective terms. Vox and other product names identify inspiration or compatible workflows without implying affiliation, endorsement, or inclusion of brand assets.

## Referenced projects

| Source | Inspected revision | Recorded integration |
| --- | --- | --- |
| [vox-director](https://github.com/Alisa0808/vox-director) | `668ec3946fe0139bc985313b15c1a300fca42f94` | Narrative arc, hook/ending and coverage decisions; [boundary](references/director-source-notes.md) |
| [gbro-collage-broll](https://github.com/pyang5166/gbro-collage-broll) | `a1a4ee2e2abf7d44e460026b706d0c72c2cf8a91` | One metaphor per line, staged approval and temporal/final-frame QA; [boundary](references/broll-source-notes.md) |
| [MiniMax H3 papercraft](https://github.com/MiniMax-AI/MiniMax-H3/blob/d21241f0a4b3acbb34c97dae47fa417b7065e438/skills/papercraft-stop-motion-explainer/SKILL.md) | `d21241f0a4b3acbb34c97dae47fa417b7065e438` | Optional layered paper mechanics; [boundary](references/papercraft-source-notes.md) |
| [MiniMax H3 paper collage](https://github.com/MiniMax-AI/MiniMax-H3/blob/d21241f0a4b3acbb34c97dae47fa417b7065e438/skills/paper-collage-explainer-generator/SKILL.md) | same H3 revision | Contact/settle sequence and material provenance; [boundary](references/broll-source-notes.md) |

The recorded integration uses independently expressed workflow mechanisms. Upstream model weights, provider clients, automatic paid-generation code and demonstration media are not included. The source notes describe accepted and deliberately excluded mechanisms; they should be reviewed again if code or text is later copied rather than independently implemented.

License evidence rechecked on 2026-09-06: [vox-director current LICENSE](https://github.com/Alisa0808/vox-director/blob/main/LICENSE) and [gbro pinned LICENSE](https://github.com/pyang5166/gbro-collage-broll/blob/a1a4ee2e2abf7d44e460026b706d0c72c2cf8a91/LICENSE) identify MIT. The historical vox-director license fetch was unavailable in this review, so the current license is not presented as fresh verification of that pinned revision's terms.

MiniMax references the [MiniMax H3 Community License](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE), which includes scope and use/distribution conditions. Do not relabel it MIT or assume it permits unrestricted redistribution. This repository does not license or distribute the H3 model or upstream documentation.

If future contributions include substantial upstream code or text, retain the applicable copyright and license notices and review compatibility before release. Attribution alone is not permission to copy.

## Runtime tools and user assets

Python and FFmpeg are separately installed, not vendored. FFmpeg build/codec terms remain applicable to their distribution. External generation services retain their own terms, availability and pricing; this package grants no access to them.

User images, likenesses, audio, logos, fonts and generated outputs are not automatically covered by a code license. Keep their provenance/consents in the private project unless explicit permission permits publication. No commercial or factual reliability guarantee is inferred from a passing local test.
