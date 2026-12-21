# Direct image2 storyboard workflow

## Locked route

For new full explainers, use exactly:

- `storyboard.provider: built-in-imagegen`
- `storyboard.model: gpt-image-2`
- `storyboard.generation_mode: first-last-per-clip`
- `storyboard.reference_pack_mode: first-last`
- `storyboard.budget_unit: generations`
- `storyboard.credits_per_generation: 1`

The manifest model value is the skill's routing lock. The built-in image generator is the callable implementation and exposes no per-call browser model picker. Do not silently substitute Google Flow, Gemini image creation, another image model, Browser, or Computer Use.

Check that the host actually exposes this tool and supports local reference images. The manifest's model string alone is not evidence of the backend model selected by the host. If no compatible tool is callable, produce only the plan and prompts, keep frames planned, and report the missing capability. Do not claim images were generated, invent output paths, or approve absent images. Follow the host tool's actual save/output contract when it does not accept a destination path directly.

## Authorization boundary

The user's approval of the complete plan authorizes exactly the declared storyboard frame count plus the declared retry allowance. Run the storyboard production gate, but do not add a storyboard price confirmation or a second user approval after it passes.

Never generate a frame whose status is not `approved`. Never exceed `storyboard.retry_allowance` without new approval.

The approval packet must make raw-image typography explicit. New projects use `adaptive-integrated`: honor an explicit Chinese, English, or bilingual request, otherwise resolve the language from project metadata and content; then decide text on the generated opening and closing beats. Text-bearing boundary beats use exact `onscreen_text`/`text_layout`, while visual-only boundary beats prohibit invented lettering. Ungenerated middle beats must not require integrated image typography; move essential wording to a boundary frame, split the clip, or use deterministic post text. `one-image-per-beat` and `three-frame` remain legacy compatibility modes. `post-deterministic` is retained only for fully accepted legacy storyboard packages and must never be selected for new or regenerated work.

## Generation sequence

1. Scaffold all prompts and run `validate_project.py --stage storyboard` plus the `storyboard-generation` production gate.
2. Generate the first clip's opening frame in a single built-in image call with no reference images. Copy the result directly to its declared `image_file`, which must equal `storyboard.style_anchor_image`.
3. Inspect the opening frame at full size. If accepted, it becomes the immutable master style anchor.
4. Generate the first clip's closing frame, then each later clip's opening and closing frame in separate built-in calls. Always pass the master anchor through `referenced_image_paths`. The prompt must also name the anchor path and demand exact continuity of palette, paper material, outlines, grain, cutout treatment, shadow, and composition density.
5. Do not generate middle-beat stills. The middle beat remains in the motion contract and is interpolated between the approved opening and closing visual states.
6. Save every result directly to its declared `image_file`. Do not use the storyboard download folder for this route.
7. Run `inspect_direct_storyboards.py`, create a contact sheet when useful, and visually inspect every generated frame.
8. Mark a frame `accepted` only after technical and creative QA. Then run the video-generation gate, which must require exactly two accepted references per clip.

Use only the master style anchor as the mandatory reference so approved frames can be generated independently. A prior accepted frame may be added as a second reference when continuity of a recurring object materially depends on it; never replace the master anchor.

## Retry rules

- Reject and retry only the failed frame.
- Keep the prompt's three style signatures unchanged.
- Reuse the same accepted master anchor.
- Record the retry against `storyboard.credits_spent` and remain inside `storyboard.retry_allowance`.
- Replacing S01 invalidates all dependent storyboard frames and requires a new approval packet.

## Legacy fallback

`google-flow` or `gemini` with model `image-2` remains a compatibility route only when the user explicitly asks to operate Google Image 2 manually. Follow `image2-storyboard-workflow.md` in that case. It is never the default and must not be activated because the direct route merely needs a retry.
