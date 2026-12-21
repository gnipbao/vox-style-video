#!/usr/bin/env python3
"""Create direct-image or legacy Image 2 prompts for declared storyboard frames."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from production_profiles import (
    CRAFT_LOCK,
    DEPTH_PLAN_FIELDS,
    DIRECTOR_LOCK,
    MATERIAL_PROVENANCE_LOCK,
    MATERIAL_SUBSTITUTION_LOCK,
    PAPER_MECHANISM_FIELDS,
    craft_negative_rules,
    craft_contract_fields_present,
    craft_profile_active,
    director_contract_active,
)
from prompt_contracts import canonical_prompt_text, render_exact_text_block
from theme_presets import render_distinctiveness_contract, resolve_theme
from text_policy import (
    ACTIVE_TEXT_MODE,
    DECLARED_TEXT_PRECEDENCE_LOCK,
    DECLARED_TEXT_PRECEDENCE_RULE,
    EXPLICIT_TEXT_LANGUAGES,
    beat_has_text,
    language_typography_rule,
    resolve_text_language,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to schema 1.2 through 1.6 project.json")
    parser.add_argument("--clip", help="Optional clip id; defaults to all clips")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def resolve_path(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


def require_text(container: dict[str, Any], key: str, label: str) -> str:
    value = container.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}.{key} must be a non-empty string")
    return canonical_prompt_text(value)


def require_text_list(value: Any, label: str) -> list[str]:
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    if isinstance(value, list) and value and all(isinstance(item, str) and item.strip() for item in value):
        return [item.strip() for item in value]
    raise ValueError(f"{label} must contain one or more exact strings")


def require_onscreen_text(beat: dict[str, Any], label: str, text_language: str) -> dict[str, list[str]]:
    value = beat.get("onscreen_text")
    if text_language == "zh-CN+en-US":
        if not isinstance(value, dict) or set(value) != {"zh-CN", "en-US"}:
            raise ValueError(
                f"{label}.onscreen_text must contain exactly zh-CN and en-US keys in bilingual mode"
            )
        chinese = require_text_list(value["zh-CN"], f"{label}.onscreen_text.zh-CN")
        english = require_text_list(value["en-US"], f"{label}.onscreen_text.en-US")
        if len(chinese) != len(english):
            raise ValueError(f"{label}.onscreen_text bilingual lists must contain the same number of paired strings")
        return {"zh-CN": chinese, "en-US": english}
    if isinstance(value, dict):
        if set(value) != {text_language}:
            raise ValueError(f"{label}.onscreen_text must contain only the {text_language} key")
        value = value[text_language]
    return {text_language: require_text_list(value, f"{label}.onscreen_text")}


def render_prompt(
    project: dict[str, Any],
    style: dict[str, Any],
    storyboard: dict[str, Any],
    clip: dict[str, Any],
    beat: dict[str, Any],
    frame_index: int,
) -> str:
    project_data = project["project"]
    signature = require_text(style, "prompt_signature", "style")
    core_signature = style.get("core_prompt_signature")
    topic_signature = style.get("topic_prompt_signature")
    theme_signature = style.get("theme_prompt_signature")
    core_invariants = style.get("core_invariants", [])
    topic_motifs = style.get("topic_motifs", [])
    topic_avoid = style.get("topic_avoid", [])
    art_direction_id = style.get("theme_id") or style.get("topic_style_id", "legacy-single-layer-style")
    selection_mode = style.get("theme_selection_mode") or style.get("topic_selection_mode", "legacy-manual-style")
    selection_reason = style.get("theme_selection_reason") or style.get(
        "topic_selection_reason", "legacy schema style"
    )
    palette = style.get("palette", [])
    negatives = style.get("negative_prompt", [])
    target = project_data.get("target_resolution", {})
    compositions = style.get("composition_by_aspect_ratio", {})
    resolved_composition = (
        compositions.get(project_data.get("aspect_ratio"), style.get("composition"))
        if isinstance(compositions, dict)
        else style.get("composition")
    )
    text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
    text_language = resolve_text_language(project)
    direct_builtin = storyboard.get("provider") == "built-in-imagegen"
    director_active = director_contract_active(project)
    director = project.get("director") if director_active else None
    if director_active and not isinstance(director, dict):
        raise ValueError("director must be an object when its production contract is active")
    craft_active = craft_profile_active(style)
    if craft_contract_fields_present(project) and not craft_active:
        raise ValueError(
            "paper_mechanism/depth_plan fields require an explicit craft profile id and signature"
        )
    craft_signature = require_text(style, "craft_prompt_signature", "style") if craft_active else None
    paper_mechanism = clip.get("paper_mechanism") if craft_active else None
    depth_plan = beat.get("depth_plan") if craft_active else None
    if craft_active and not isinstance(paper_mechanism, dict):
        raise ValueError(f"{clip.get('id')}.paper_mechanism must be an object")
    if craft_active and not isinstance(depth_plan, dict):
        raise ValueError(f"{clip.get('id')}.beats[{frame_index}].depth_plan must be an object")
    material_provenance_active = (
        isinstance(project.get("production_gate"), dict)
        and project["production_gate"].get("material_provenance_required") is True
    )
    adaptive_text = text_mode == ACTIVE_TEXT_MODE
    integrated_text = text_mode == "integrated-exact"
    has_text = beat_has_text(beat)
    distinctiveness_lines: list[str] = []
    if theme_signature:
        theme_style = style.get("theme")
        if not isinstance(theme_style, dict) or not isinstance(theme_style.get("distinctiveness"), dict):
            theme_style = resolve_theme(
                str(style.get("theme_id")),
                "full-explainer",
                str(project_data.get("aspect_ratio")),
            )["style"]
        distinctiveness_lines = render_distinctiveness_contract(
            theme_style,
            application_scope="the full generated frame without replacing story evidence or protected safe zones",
            minimum_required=3,
            typography_mode=(
                "generated only for the declared exact string"
                if integrated_text or has_text
                else "visual-only frame; reserve for deterministic post and do not invent text"
            ),
        )
    if (adaptive_text or integrated_text) and text_language not in EXPLICIT_TEXT_LANGUAGES:
        raise ValueError(f"resolved storyboard text language must be one of {sorted(EXPLICIT_TEXT_LANGUAGES)}")
    onscreen_text = (
        require_onscreen_text(beat, f"{clip.get('id')}.beats[{frame_index}]", str(text_language))
        if integrated_text or has_text
        else {}
    )
    rendered_core_invariants = [
        value
        for value in core_invariants
        if text_mode == "post-deterministic"
        or value != "critical wording, numbers, subtitles, and calls to action rendered deterministically in post"
    ]
    first_frame = clip.get("id") == project["clips"][0].get("id") and frame_index == 0
    anchor_instruction = (
        "This is the master style-anchor frame. Keep it exceptionally clear; after approval it will be reused as the visual reference for every later storyboard image."
        if first_frame
        else f"Use the accepted master style-anchor image at {storyboard.get('style_anchor_image')} as an image reference and match its materials, outlines, grain, palette, cutout treatment, and composition density exactly."
    )
    time_range = f"{float(beat['start']):.2f}-{float(beat['end']):.2f}s"
    lines = [
        signature,
        *([str(core_signature)] if core_signature else []),
        *([str(theme_signature)] if theme_signature else []),
        *([str(topic_signature)] if topic_signature else []),
        *([DIRECTOR_LOCK] if director_active else []),
        *([str(craft_signature)] if craft_signature else []),
        *([MATERIAL_PROVENANCE_LOCK] if material_provenance_active else []),
        *([MATERIAL_SUBSTITUTION_LOCK] if material_provenance_active else []),
        (
            "Generate exactly one still storyboard keyframe with the built-in gpt-image-2 route. Do not generate video, animation, a contact sheet, or multiple panels."
            if direct_builtin
            else "Generate exactly one still storyboard keyframe with Google Image 2. Do not generate video, animation, a contact sheet, or multiple panels."
        ),
        "",
        f"Canvas: {project_data.get('orientation')} {project_data.get('aspect_ratio')}, target {target.get('width')}x{target.get('height')}. Compose for the full frame and keep all important subjects inside a 10% safe area.",
        f"Clip: {clip.get('id')} — {clip.get('purpose')}",
        f"Beat: {time_range}, narration anchor: “{require_text(beat, 'anchor', str(clip.get('id')) + '.beat')}”",
        f"Frozen visual moment: {require_text(beat, 'visual', str(clip.get('id')) + '.beat')}",
        "",
        anchor_instruction,
        *(
            [
                "",
                "Director plan — preserve the declared storytelling choice:",
                f"- Arc: {require_text(director, 'arc', 'director')}",
                f"- Why this arc: {require_text(director, 'selection_reason', 'director')}",
                f"- Hook type: {require_text(director, 'hook_type', 'director')}",
                f"- Ending: {require_text(director, 'ending', 'director')}",
                f"- Coverage policy: {require_text(director, 'coverage_policy', 'director')}",
                f"- Camera variation policy: {require_text(director, 'camera_variation_policy', 'director')}",
                *(
                    [f"- Coverage exception: {canonical_prompt_text(clip['coverage_exception'])}"]
                    if isinstance(clip.get("coverage_exception"), str) and clip["coverage_exception"].strip()
                    else []
                ),
                *(
                    [f"- Camera variation exception: {canonical_prompt_text(director['camera_variation_exception'])}"]
                    if isinstance(director.get("camera_variation_exception"), str)
                    and director["camera_variation_exception"].strip()
                    else []
                ),
                f"- Beat framing: {require_text(beat, 'framing', str(clip.get('id')) + '.beat')}",
            ]
            if isinstance(director, dict)
            else []
        ),
        *(
            [
                "",
                "Papercraft diorama depth and mechanism lock:",
                f"- {CRAFT_LOCK}",
                f"- Clip mechanism: {paper_mechanism.get('type')}",
                *[
                    f"- Mechanism {field.replace('_', ' ')}: {require_text(paper_mechanism, field, str(clip.get('id')) + '.paper_mechanism')}"
                    for field in PAPER_MECHANISM_FIELDS
                ],
                *[
                    f"- Depth {field.replace('_', ' ')}: {require_text(depth_plan, field, str(clip.get('id')) + '.beat.depth_plan')}"
                    for field in DEPTH_PLAN_FIELDS
                ],
                *[f"- Craft avoid: {rule}" for rule in craft_negative_rules()],
            ]
            if isinstance(paper_mechanism, dict) and isinstance(depth_plan, dict)
            else []
        ),
        "",
        "Vox editorial core — never override with topic decoration:",
        *[f"- {value}" for value in rendered_core_invariants],
        "",
        f"Registered art direction: {art_direction_id}",
        f"- Selection mode: {selection_mode}",
        f"- Selection reason: {selection_reason}",
        f"- Topic evidence motifs inside this art direction: {', '.join(str(value) for value in topic_motifs)}",
        f"- Topic-specific avoid: {', '.join(str(value) for value in topic_avoid)}",
        *(
            ["", "Theme distinctiveness contract — prevent convergence with neighboring presets:", *distinctiveness_lines]
            if distinctiveness_lines
            else []
        ),
        "",
        "Resolved shared visual system — reproduce literally:",
        f"- Visual identity: {style.get('visual_identity')}",
        f"- Palette: {', '.join(str(value) for value in palette)}",
        f"- Paper/materials: {style.get('paper')}",
        f"- Halftone/line treatment: {style.get('halftone')}",
        f"- Subject treatment: {style.get('subject_treatment')}",
        f"- Composition: {resolved_composition}",
        f"- Shadow: {style.get('shadow')}",
        f"- Typography policy: {style.get('typography_policy')}",
        *(
            [
                f"- {MATERIAL_PROVENANCE_LOCK}",
                f"- {MATERIAL_SUBSTITUTION_LOCK}",
                "- Material provenance: use only paper stock, aging, grain, wrinkles and stains declared by the selected registered theme and accepted style anchor; preserve approved aged/newsprint treatment and reject unapproved substitution or distress.",
            ]
            if material_provenance_active
            else []
        ),
        "",
        "Make the image read as one decisive editorial frame. Show the intended motion only through pose, direction, layering, arrows, or before/after spatial tension; never add motion blur.",
        f"Avoid: {', '.join(str(value) for value in negatives)}",
    ]
    if adaptive_text or integrated_text:
        lines.extend(
            [
                "",
                f"TEXT_LANGUAGE_RESOLVED:{text_language}",
                f"{DECLARED_TEXT_PRECEDENCE_LOCK} — {DECLARED_TEXT_PRECEDENCE_RULE}",
            ]
        )
    if integrated_text or has_text:
        exact_text_block = render_exact_text_block(onscreen_text, str(text_language))
        lines.extend(
            [
                "",
                f"TEXT_FIDELITY_LOCK:{text_language} — exact image-and-text generation is required for this beat.",
                f"Render only the following exact {text_language} text, including capitalization, punctuation, separators, and line breaks:",
                exact_text_block,
                "Text placement and hierarchy: "
                + (
                    require_text(beat, "text_layout", str(clip.get("id")) + ".beat")
                    if "text_layout" in beat
                    else "one large editorial headline card inside the safe area"
                ),
                language_typography_rule(str(text_language)),
                "Preserve the exact character count and line breaks. Do not transliterate, paraphrase, translate, duplicate, add decorative pseudo-characters, or invent any other letters, numerals, captions, labels, logos, or watermarks.",
                "The declared words are part of the generated artwork in this same pass, not a separate overlay or post-production layer. If an exact string cannot be rendered reliably, leave that designated text card blank instead of producing malformed or substitute glyphs.",
            ]
        )
    elif adaptive_text:
        lines.extend(
            [
                "TEXT_POLICY_LOCK:visual-only-beat — this beat does not need informational typography.",
                "Do not invent letters, pseudo-characters, numerals, captions, labels, logos, or watermarks. Keep the visual composition complete without an empty placeholder card.",
            ]
        )
    else:
        lines.append(
            "No logos, watermarks, subtitles, exact labels, factual numbers, or critical readable wording. Reserve clean zones for deterministic post typography."
        )
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    if not project_path.is_file():
        print(f"ERROR: project file does not exist: {project_path}", file=sys.stderr)
        return 1

    try:
        project = json.loads(project_path.read_text(encoding="utf-8"))
        if project.get("schema_version") not in {"1.2", "1.3", "1.4", "1.5", "1.6"}:
            raise ValueError("storyboard prompt scaffolding requires schema_version '1.2' through '1.6'")
        style = project.get("style")
        storyboard = project.get("storyboard")
        clips = project.get("clips")
        if not isinstance(style, dict) or not isinstance(storyboard, dict) or not isinstance(clips, list):
            raise ValueError("project must contain style, storyboard, and clips")
        provider = storyboard.get("provider")
        model = storyboard.get("model")
        if provider == "built-in-imagegen" and model != "gpt-image-2":
            raise ValueError("storyboard.model must be 'gpt-image-2' for built-in-imagegen")
        if provider in {"gemini", "google-flow"} and model != "image-2":
            raise ValueError("storyboard.model must be 'image-2' for legacy Gemini or Google Flow")
        if project.get("schema_version") in {"1.3", "1.4", "1.5"} and style.get("topic_style_id") == "unset-topic-style":
            raise ValueError("select a topic style before scaffolding storyboard prompts")
        if project.get("schema_version") == "1.6" and not style.get("theme_prompt_signature"):
            raise ValueError("select one registered shared theme before scaffolding storyboard prompts")

        selected = [clip for clip in clips if not args.clip or clip.get("id") == args.clip]
        if not selected:
            raise ValueError(f"clip not found: {args.clip}")

        written: list[Path] = []
        base = project_path.parent
        for clip in selected:
            beats = clip.get("beats")
            frames = clip.get("storyboard_frames")
            if not isinstance(beats, list) or not beats or not isinstance(frames, list) or not frames:
                raise ValueError(f"{clip.get('id')} must contain beats and declared storyboard frames")
            for frame in frames:
                if not isinstance(frame, dict):
                    raise ValueError(f"{clip.get('id')} contains an invalid storyboard frame")
                beat_index = frame.get("beat_index")
                if not isinstance(beat_index, int) or isinstance(beat_index, bool) or not 0 <= beat_index < len(beats):
                    raise ValueError(f"{frame.get('id')}.beat_index must select an existing beat")
                beat = beats[beat_index]
                if not isinstance(beat, dict):
                    raise ValueError(f"{clip.get('id')} contains an invalid beat or storyboard frame")
                prompt_value = frame.get("prompt_file")
                if not isinstance(prompt_value, str) or not prompt_value:
                    raise ValueError(f"{frame.get('id')}.prompt_file must be a non-empty path")
                prompt_path = resolve_path(base, prompt_value)
                if prompt_path.exists() and not args.overwrite:
                    raise ValueError(f"output exists; pass --overwrite to replace it: {prompt_path}")
                prompt_path.parent.mkdir(parents=True, exist_ok=True)
                prompt_path.write_text(
                    render_prompt(project, style, storyboard, clip, beat, beat_index),
                    encoding="utf-8",
                )
                written.append(prompt_path)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"written": [str(path) for path in written]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
