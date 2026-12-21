#!/usr/bin/env python3
"""Render deterministic full-explainer video prompts from schema 1.5 or 1.6."""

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
    MOTION_LOCK,
    PAPER_CONTACT_SEQUENCE_LOCK,
    PAPER_MECHANISM_FIELDS,
    craft_negative_rules,
    craft_contract_fields_present,
    craft_profile_active,
    director_contract_active,
)
from prompt_contracts import canonical_prompt_text
from theme_presets import render_distinctiveness_contract, resolve_theme
from text_policy import (
    ACTIVE_TEXT_MODE,
    DECLARED_TEXT_PRECEDENCE_LOCK,
    DECLARED_TEXT_PRECEDENCE_RULE,
    beat_has_text,
    clip_has_text,
    resolve_text_language,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to project.json")
    parser.add_argument("--clip", action="append", dest="clip_ids", help="Only render this clip id; repeatable")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing prompt files")
    return parser.parse_args()


def load_project(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"project file does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValueError("project root must be an object")
    if data.get("schema_version") not in {"1.5", "1.6"}:
        raise ValueError("full video prompt scaffolding requires schema_version '1.5' or '1.6'")
    return data


def safe_output_path(base: Path, value: Any) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("clip.prompt_file must be a non-empty project-relative path")
    rel = Path(value)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"unsafe prompt path: {value}")
    return (base / rel).resolve()


def format_timestamp(seconds: float) -> str:
    minutes = int(seconds // 60)
    remainder = seconds - (minutes * 60)
    if remainder.is_integer():
        second_text = f"{int(remainder):02d}"
    else:
        second_text = f"{remainder:04.1f}"
    return f"{minutes:02d}:{second_text}"


def require_text(mapping: dict[str, Any], field: str, label: str) -> str:
    value = mapping.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}.{field} must be a non-empty string")
    return canonical_prompt_text(value)


def require_exact_text(mapping: dict[str, Any], field: str, label: str) -> str:
    value = mapping.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}.{field} must be a non-empty string")
    return value.strip()


def render_prompt(data: dict[str, Any], clip: dict[str, Any], clip_index: int) -> str:
    project = data.get("project", {})
    style = data.get("style", {})
    storyboard = data.get("storyboard", {})
    motion = clip.get("motion_contract")
    beats = clip.get("beats")
    frames = clip.get("storyboard_frames")
    if not isinstance(motion, dict):
        raise ValueError(f"{clip.get('id', 'clip')}.motion_contract must be an object")
    if not isinstance(beats, list) or not beats:
        raise ValueError(f"{clip.get('id', 'clip')}.beats must be a non-empty array")
    if not isinstance(frames, list) or not frames:
        raise ValueError(f"{clip.get('id', 'clip')}.storyboard_frames must be a non-empty array")
    reference_pack_mode = storyboard.get("reference_pack_mode", "anchor-plus-beats")
    if reference_pack_mode == "first-last":
        expected_indices = [0, len(beats) - 1]
        actual_indices = [frame.get("beat_index") for frame in frames if isinstance(frame, dict)]
        if len(frames) != 2 or actual_indices != expected_indices:
            raise ValueError(
                f"{clip.get('id', 'clip')}.storyboard_frames must contain exactly opening and closing beat references"
            )
    elif len(frames) != len(beats):
        raise ValueError(f"{clip.get('id', 'clip')}.storyboard_frames must align 1:1 with beats")

    signatures = [
        require_text(style, "prompt_signature", "style"),
        require_text(style, "core_prompt_signature", "style"),
    ]
    if data.get("schema_version") == "1.6":
        signatures.append(require_text(style, "theme_prompt_signature", "style"))
        signatures.append(require_text(style, "narration_prompt_signature", "style"))
    else:
        signatures.append(require_text(style, "topic_prompt_signature", "style"))
    director_active = director_contract_active(data)
    director = data.get("director") if director_active else None
    if director_active:
        if not isinstance(director, dict):
            raise ValueError("director must be an object when its production contract is active")
        signatures.append(DIRECTOR_LOCK)
    craft_active = craft_profile_active(style)
    if craft_contract_fields_present(data) and not craft_active:
        raise ValueError(
            "paper_mechanism/depth_plan fields require an explicit craft profile id and signature"
        )
    paper_mechanism = clip.get("paper_mechanism") if craft_active else None
    if craft_active:
        signatures.append(require_text(style, "craft_prompt_signature", "style"))
        if not isinstance(paper_mechanism, dict):
            raise ValueError(f"{clip.get('id', 'clip')}.paper_mechanism must be an object")
    material_provenance_active = (
        isinstance(data.get("production_gate"), dict)
        and data["production_gate"].get("material_provenance_required") is True
    )
    if material_provenance_active:
        signatures.append(MATERIAL_PROVENANCE_LOCK)
        signatures.append(MATERIAL_SUBSTITUTION_LOCK)
    signatures.append(MOTION_LOCK)
    clip_id = require_text(clip, "id", "clip")
    duration = clip.get("duration_seconds")
    forbidden = motion.get("forbidden_motion")
    if not isinstance(forbidden, list) or not forbidden:
        raise ValueError(f"{clip_id}.motion_contract.forbidden_motion must be a non-empty array")

    text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
    requested_text_language = storyboard.get("text_language", "auto")
    resolved_text_language = resolve_text_language(data)
    this_clip_has_text = clip_has_text(clip)
    distinctiveness_lines: list[str] = []
    if data.get("schema_version") == "1.6":
        theme_style = style.get("theme")
        if not isinstance(theme_style, dict) or not isinstance(theme_style.get("distinctiveness"), dict):
            theme_style = resolve_theme(
                str(style.get("theme_id")),
                "full-explainer",
                str(project.get("aspect_ratio")),
            )["style"]
        distinctiveness_lines = render_distinctiveness_contract(
            theme_style,
            application_scope="accepted storyboard layers and any newly exposed background; preserve approved subjects and text",
            minimum_required=3,
            typography_mode="preserve approved typography pixel-faithfully; do not create new text",
        )

    lines = [
        f"# {clip_id} — full explainer video generation prompt",
        "",
        *signatures,
        "",
        "## Delivery lock",
        "",
        f"- Duration: exactly {duration:g} seconds",
        f"- Aspect ratio: {project.get('aspect_ratio', '')}",
        f"- Language: {project.get('language', '')}",
        f"- Narrator: {style.get('narrator', '')}",
        f"- Text mode: {text_mode}",
        f"- Text language requested: {requested_text_language}",
        f"- TEXT_LANGUAGE_RESOLVED:{resolved_text_language}",
        "- Build from the accepted storyboard images only; preserve their subjects, palette, paper texture, keylines, and composition hierarchy.",
        "- Animate one visible action at a time. Every layer group must enter, perform one readable action, then settle before the next group begins.",
        *(
            ["", "## Theme distinctiveness lock", "", *[f"- {line}" for line in distinctiveness_lines]]
            if distinctiveness_lines
            else []
        ),
        "",
        "## Approved storyboard references",
        "",
    ]
    for frame in frames:
        lines.append(
            f"- {frame.get('id', '')}: {frame.get('image_file', '')} "
            f"(beat {int(frame.get('beat_index', 0)) + 1}; required status: accepted)"
        )

    lines.extend(
        [
            "",
            "## Narration lock",
            "",
            require_exact_text(clip, "voiceover", clip_id),
        ]
    )
    if isinstance(director, dict):
        lines.extend(
            [
                "",
                "## Director plan",
                "",
                f"- Arc: {require_text(director, 'arc', 'director')}",
                f"- Selection reason: {require_text(director, 'selection_reason', 'director')}",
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
            ]
        )
    lines.extend(
        [
            "",
            "## Motion contract",
            "",
            f"Camera policy: {require_text(motion, 'camera_policy', clip_id + '.motion_contract')}",
            f"Opening state: {require_text(motion, 'opening_state', clip_id + '.motion_contract')}",
            f"Closing state: {require_text(motion, 'closing_state', clip_id + '.motion_contract')}",
            f"Transition out: {require_text(motion, 'transition_out', clip_id + '.motion_contract')}",
            f"Closing hold: {motion.get('closing_hold_seconds')} seconds with no new object, cut, zoom, or text mutation.",
            f"Max simultaneous actions: {motion.get('max_simultaneous_actions')}",
            "Forbidden motion: " + "; ".join(canonical_prompt_text(item) for item in forbidden),
        ]
    )
    if isinstance(paper_mechanism, dict):
        lines.extend(
            [
                "",
                "## Papercraft mechanism",
                "",
                f"- {CRAFT_LOCK}",
                f"- Type: {require_text(paper_mechanism, 'type', clip_id + '.paper_mechanism')}",
                *[
                    f"- {field.replace('_', ' ').title()}: {require_text(paper_mechanism, field, clip_id + '.paper_mechanism')}"
                    for field in PAPER_MECHANISM_FIELDS
                ],
                f"- Physical contact sequence: {PAPER_CONTACT_SEQUENCE_LOCK}; stepped move → brief contact → one restrained micro-rebound → press flat → settle and lock before the next layer acts.",
                *[f"- Craft avoid: {rule}" for rule in craft_negative_rules()],
            ]
        )
    lines.extend(["", "## Beat-by-beat animation", ""])
    for beat_index, beat in enumerate(beats):
        beat_motion = beat.get("motion")
        if not isinstance(beat_motion, dict):
            raise ValueError(f"{clip_id}.beats[{beat_index}].motion must be an object")
        lines.extend(
            [
                f"### [{format_timestamp(float(beat['start']))}–{format_timestamp(float(beat['end']))}] "
                f"On phrase: {require_text(beat, 'anchor', clip_id + '.beat')}",
                "",
                f"- Storyboard target: {require_text(beat, 'visual', clip_id + '.beat')}",
                f"- Layer group: {require_text(beat_motion, 'layer_group', clip_id + '.beat.motion')}",
                f"- Entry: {require_text(beat_motion, 'entry', clip_id + '.beat.motion')}",
                f"- Action: {require_text(beat_motion, 'action', clip_id + '.beat.motion')}",
                f"- Settle: {require_text(beat_motion, 'settle', clip_id + '.beat.motion')}",
                f"- Energy: {require_text(beat_motion, 'energy', clip_id + '.beat.motion')}",
            ]
        )
        if director_active:
            lines.append(f"- Framing: {require_text(beat, 'framing', clip_id + '.beat')}")
        if craft_active:
            depth_plan = beat.get("depth_plan")
            if not isinstance(depth_plan, dict):
                raise ValueError(f"{clip_id}.beats[{beat_index}].depth_plan must be an object")
            lines.extend(
                [
                    f"- Depth {field.replace('_', ' ')}: {require_text(depth_plan, field, clip_id + '.beat.depth_plan')}"
                    for field in DEPTH_PLAN_FIELDS
                ]
            )
        lines.append("")

    continuity = (
        "Begin from the prior clip's accepted bridge composition; do not reset or dissolve the scene."
        if clip_index > 0
        else "Begin from the approved first storyboard composition; do not fade in a completed scene."
    )
    typography = str(style.get("typography_policy", "Use adaptive exact typography only where the content needs it."))
    lines.extend(
        [
            "## Continuity and finishing rules",
            "",
            f"- {continuity}",
            f"- Typography: {typography}",
            *(
                [
                    f"- {MATERIAL_PROVENANCE_LOCK}: paper stock, aging intensity, grain, wrinkles and stains must come only from the selected registered theme and accepted storyboards; preserve an approved aged/newsprint finish when declared, and never substitute unapproved kraft, yellowing, dirt or distress.",
                    f"- {MATERIAL_SUBSTITUTION_LOCK}",
                ]
                if material_provenance_active
                else [
                    "- Material provenance guidance: preserve the selected theme and accepted storyboard materials; do not introduce unapproved paper aging or distress."
                ]
            ),
            "- Registered theme avoid: "
            + "; ".join(canonical_prompt_text(item) for item in style.get("negative_prompt", [])),
            "- Preserve a stable bridge or clean closing hold for the contracted duration.",
            "- Reject generic Ken Burns motion, constant floating, random camera orbit, object morphing, style drift, and invented decorative layers.",
        ]
    )
    if text_mode in {ACTIVE_TEXT_MODE, "integrated-exact"} and this_clip_has_text:
        lines.extend(
            [
                f"- {DECLARED_TEXT_PRECEDENCE_LOCK}: {DECLARED_TEXT_PRECEDENCE_RULE}",
                f"- TEXT_PRESERVATION_LOCK:{resolved_text_language}: preserve every approved text pixel exactly.",
                "- Treat all approved text cards as rigid artwork. They may translate with their paper layer, but letters, glyphs, spelling, punctuation, capitalization, line breaks, and bilingual pair order must never morph, redraw, dissolve, mirror, or regenerate.",
                "- Approved exact text by beat:",
            ]
        )
        for beat_index, beat in enumerate(beats, start=1):
            if beat_has_text(beat):
                lines.append(
                    f"  - Beat {beat_index}: {json.dumps(beat.get('onscreen_text'), ensure_ascii=False, separators=(',', ':'))}"
                )
            else:
                lines.append(f"  - Beat {beat_index}: visual-only; do not invent text")
    elif text_mode == ACTIVE_TEXT_MODE:
        lines.extend(
            [
                f"- {DECLARED_TEXT_PRECEDENCE_LOCK}: {DECLARED_TEXT_PRECEDENCE_RULE}",
                "- TEXT_POLICY_LOCK:visual-only-clip: this clip has no approved informational text.",
                "- Do not invent letters, pseudo-characters, numerals, captions, labels, logos, or watermarks during animation.",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    try:
        data = load_project(project_path)
        clips = data.get("clips")
        if not isinstance(clips, list) or not clips:
            raise ValueError("clips must be a non-empty array")
        selected = set(args.clip_ids or [])
        known_ids = {clip.get("id") for clip in clips if isinstance(clip, dict)}
        unknown = selected - known_ids
        if unknown:
            raise ValueError(f"unknown clip ids: {', '.join(sorted(unknown))}")
        written = 0
        for clip_index, clip in enumerate(clips):
            if not isinstance(clip, dict):
                raise ValueError(f"clips[{clip_index}] must be an object")
            if selected and clip.get("id") not in selected:
                continue
            output = safe_output_path(project_path.parent, clip.get("prompt_file"))
            if output.exists() and not args.overwrite:
                raise ValueError(f"prompt already exists (use --overwrite): {output}")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(render_prompt(data, clip, clip_index), encoding="utf-8")
            print(f"WROTE: {output}")
            written += 1
        print(f"Rendered {written} video prompt(s).")
        return 0
    except (ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
