# Manual generation and download handoff

## Contract

Use schema 1.6 `manual-guided` mode for new full explainers. Codex directly generates approved storyboards through the locked built-in image2 route, then prepares the shared theme lock, motion contracts, video prompts, attachment order, filenames, budget limits, production-gate reports, ingest checks, and local assembly. Schema 1.4/1.5 projects remain compatible. The user personally operates Google Flow or Gemini only for video generation.

Do not invoke Browser, Computer Use, Playwright, AppleScript, or coordinate-based automation for the manual video workflow. Do not type credentials, submit video requests, approve charges, or retry video generations on the user's behalf.

## 1. Build the handoff packet

After writing all image2 storyboard and video prompt files, run:

```bash
python3 scripts/scaffold_storyboard_prompts.py /absolute/path/to/project.json
python3 scripts/scaffold_video_prompts.py /absolute/path/to/project.json
python3 scripts/build_manual_handoff.py /absolute/path/to/project.json
python3 scripts/validate_project.py /absolute/path/to/project.json --stage plan
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate plan
```

New templates use `production_gate.prompt_replay_mode: canonical-exact-v1`. Treat every scaffolded prompt as sealed: if wording or behavior must change, edit `project.json` and regenerate the prompt with `--overwrite` only after confirming that replacement is intended. Any direct prompt edit or appended instruction blocks the downstream gate.

The packet contains:

- `storyboard-script.md`: a deterministic record of exactly two direct image2 tasks per clip, opening and closing
- `video-generation-guide.md`: one manual Omni task per clip with attachment order and filename
- `download-manifest.json`: machine-readable source-to-target mapping
- a project-local video download folder; the storyboard download folder remains only for legacy compatibility

Present the packet, storyboard generation count, retry allowance, and video budget to the user. Stop until the user approves the complete plan.

The packet must explicitly state `storyboard.text_mode`, requested language, resolved language, and every per-beat typography decision. For `adaptive-integrated`, list each approved Chinese, English, or bilingual string and layout; identify visual-only beats and forbid invented lettering. Do not create a new `post-deterministic` project.

## 2. Codex generates approved storyboards directly

After plan approval, follow `direct-storyboard-workflow.md` in order:

1. Require the locked `built-in-imagegen` / `gpt-image-2` route and one output per prompt.
2. Generate S01 without a reference, inspect it, and accept it only if it establishes the full style system.
3. Pass the accepted first opening-frame path in `referenced_image_paths` for every later task.
4. Submit one built-in call for each approved opening or closing frame without rewriting its style signatures; do not submit middle-beat stills.
5. Save each result directly to the frame's declared `image_file`.
6. Do not add a storyboard price gate or ask the user to download images.

Codex then runs the technical storyboard report:

```bash
python3 scripts/inspect_direct_storyboards.py /absolute/path/to/project.json
```

Inspect every image. Mark frames `accepted` only after visual QA; a technical report does not prove art-direction quality. Validate `--stage generate` before the user starts video generation.

Require the matching production gates:

```bash
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate storyboard-generation
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate video-generation
```

The storyboard gate does not request image pricing; plan approval is the authorization boundary. Do not interpret `BLOCKED` as permission to continue. Correct only the named blockers and rerun the same command.

## 3. User generates clips manually

The user follows `video-generation-guide.md` in clip order:

1. Reuse one Flow project or Gemini conversation.
2. Select the manifest video model, ratio, duration, and one output.
3. Upload exactly two storyboard references in the listed order: the clip's opening frame, then its closing frame. Add declared owned assets only when the task lists them; do not upload a middle frame or a separate global anchor.
4. Paste the exact clip prompt.
5. Check the visible cost against the approved budget and submit personally.
6. Review the result against the task checklist; retry only inside the approved allowance.
7. Download accepted clips, rename them exactly, and put them in `manual_handoff.video_download_dir`.

If the current UI model name, supported duration, ratio, or visible price differs from the manifest, stop and report the mismatch. Update the manifest and regenerate the handoff packet; do not silently improvise.

## 4. Ingest, review, and assemble

Run the technical dry-run first:

```bash
python3 scripts/ingest_generated_media.py /absolute/path/to/project.json --phase clips
```

It must reject missing files, symlinks, wrong ratios, out-of-tolerance durations, and mixed audio presence. When all clips pass, copy them into manifest targets:

```bash
python3 scripts/ingest_generated_media.py /absolute/path/to/project.json --phase clips --apply
```

The script copies atomically and never moves or deletes the originals. Applied intake writes report schema 1.1 with per-item metadata, byte size, and SHA-256. Use `--overwrite` only after the user explicitly chooses to replace an existing imported target.

Create review sheets, inspect each clip with `qa-rubric.md`, and mark only accepted clips `accepted`. Then run:

```bash
python3 scripts/validate_project.py /absolute/path/to/project.json --stage assemble
python3 scripts/inspect_production_gate.py /absolute/path/to/project.json --gate assembly
python3 scripts/assemble_project.py /absolute/path/to/project.json
```

The assembly validator binds the report to every manifest clip in order, checks filenames and targets, re-probes the current files, compares live metadata, and verifies report 1.1 size/SHA-256. A forged report, symlink, missing/extra item, mixed media contract, or post-ingest replacement blocks assembly. Legacy report 1.0 remains readable with a warning and live re-probe but should be replaced by a new 1.1 ingest.

## Recovery

- Missing download: report the exact expected filename; do not guess from the newest file.
- Wrong filename: rename inside the download folder; do not change manifest targets casually.
- Wrong ratio or duration: reject that clip and regenerate only its task.
- Existing imported target: dry-run remains safe; require explicit replacement intent before `--overwrite`.
- Interrupted work: use `project.json`, handoff files, ingest reports, and existing target media as the source of truth.
