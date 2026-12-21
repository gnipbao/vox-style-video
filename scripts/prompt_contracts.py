#!/usr/bin/env python3
"""Canonical replay expectations mirrored by scaffolds and enforced by validators/gates."""

from __future__ import annotations

import json
import re
from collections import Counter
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
    craft_profile_active,
    director_contract_active,
)
from text_policy import (
    ACTIVE_TEXT_MODE,
    DECLARED_TEXT_PRECEDENCE_LOCK,
    DECLARED_TEXT_PRECEDENCE_RULE,
    beat_has_text,
    clip_has_text,
    resolve_text_language,
)


STORYBOARD_MATERIAL_RULE = (
    "- Material provenance: use only paper stock, aging, grain, wrinkles and stains declared by "
    "the selected registered theme and accepted style anchor; preserve approved aged/newsprint "
    "treatment and reject unapproved substitution or distress."
)
VIDEO_MATERIAL_RULE = (
    f"- {MATERIAL_PROVENANCE_LOCK}: paper stock, aging intensity, grain, wrinkles and stains must "
    "come only from the selected registered theme and accepted storyboards; preserve an approved "
    "aged/newsprint finish when declared, and never substitute unapproved kraft, yellowing, dirt or distress."
)
PAPER_CONTACT_RULE = (
    f"- Physical contact sequence: {PAPER_CONTACT_SEQUENCE_LOCK}; stepped move → brief contact → "
    "one restrained micro-rebound → press flat → settle and lock before the next layer acts."
)


def canonical_prompt_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("prompt contract text must be a non-empty string")
    return " ".join(value.split())


def exact_text_items(value: Any, text_language: str) -> dict[str, list[str]]:
    def as_list(raw: Any) -> list[str]:
        if isinstance(raw, str) and raw.strip():
            return [raw.strip()]
        if isinstance(raw, list) and raw and all(
            isinstance(item, str) and item.strip() for item in raw
        ):
            return [item.strip() for item in raw]
        raise ValueError("exact text must contain one or more non-empty strings")

    if text_language == "zh-CN+en-US":
        if not isinstance(value, dict) or set(value) != {"zh-CN", "en-US"}:
            raise ValueError("bilingual exact text must contain zh-CN and en-US")
        chinese = as_list(value["zh-CN"])
        english = as_list(value["en-US"])
        if len(chinese) != len(english):
            raise ValueError("bilingual exact text lists must have equal length")
        return {"zh-CN": chinese, "en-US": english}
    if isinstance(value, dict):
        if set(value) != {text_language}:
            raise ValueError("exact text object does not match the resolved language")
        value = value[text_language]
    return {text_language: as_list(value)}


def render_exact_text_block(items: dict[str, list[str]], text_language: str) -> str:
    if text_language == "zh-CN+en-US":
        return "\n".join(
            f'- Pair {index}: [zh-CN] “{chinese}” | [en-US] “{english}”'
            for index, (chinese, english) in enumerate(
                zip(items["zh-CN"], items["en-US"], strict=True), start=1
            )
        )
    return "\n".join(
        f'- [{text_language}] “{value}”' for value in items[text_language]
    )


def exact_text_block_violations(
    prompt: str, onscreen_text: Any, text_language: str, text_layout: Any
) -> list[str]:
    try:
        expected_block = render_exact_text_block(
            exact_text_items(onscreen_text, text_language), text_language
        )
        expected_layout = canonical_prompt_text(text_layout)
    except ValueError as exc:
        return [str(exc)]
    start_marker = (
        f"Render only the following exact {text_language} text, including capitalization, "
        "punctuation, separators, and line breaks:\n"
    )
    end_marker = "\nText placement and hierarchy: "
    marker_index = prompt.find(start_marker)
    if marker_index < 0:
        return ["exact-text section markers must occur exactly once"]
    content_start = marker_index + len(start_marker)
    content_end = content_start + len(expected_block)
    outside_expected_content = prompt[:content_start] + prompt[content_end:]
    violations: list[str] = []
    if (
        outside_expected_content.count(start_marker) != 1
        or outside_expected_content.count(end_marker) != 1
    ):
        violations.append("exact-text section markers must occur exactly once")
    if not prompt.startswith(expected_block, content_start) or not prompt.startswith(
        end_marker, content_end
    ):
        violations.append("exact onscreen-text block is stale or missing")
    layout_start = content_end + len(end_marker)
    layout_value = prompt[layout_start:].splitlines()[0] if layout_start <= len(prompt) else ""
    if layout_value != expected_layout:
        violations.append("exact text_layout is stale or missing")
    return violations


def mask_storyboard_exact_text_for_contract_scan(
    prompt: str, onscreen_text: Any, text_language: str
) -> str:
    """Mask only the canonical exact-text payload, not arbitrary prompt sections."""
    try:
        expected_block = render_exact_text_block(
            exact_text_items(onscreen_text, text_language), text_language
        )
    except ValueError:
        return prompt
    marker = (
        f"Render only the following exact {text_language} text, including capitalization, "
        "punctuation, separators, and line breaks:\n"
    )
    marker_index = prompt.find(marker)
    if marker_index < 0:
        return prompt
    content_start = marker_index + len(marker)
    if not prompt.startswith(expected_block, content_start):
        return prompt
    content_end = content_start + len(expected_block)
    return prompt[:content_start] + "<APPROVED_EXACT_TEXT_MASKED>" + prompt[content_end:]


def mask_video_narration_for_contract_scan(prompt: str, voiceover: Any) -> str:
    """Mask the manifest-bound narration payload while preserving every section around it."""
    if not isinstance(voiceover, str) or not voiceover.strip():
        return prompt
    marker = "## Narration lock\n\n"
    marker_index = prompt.find(marker)
    if marker_index < 0:
        return prompt
    content_start = marker_index + len(marker)
    expected = voiceover.strip()
    if not prompt.startswith(expected, content_start):
        return prompt
    content_end = content_start + len(expected)
    return prompt[:content_start] + "<APPROVED_NARRATION_MASKED>" + prompt[content_end:]


def _text(mapping: dict[str, Any], field: str) -> str:
    return canonical_prompt_text(mapping.get(field))


def format_timestamp(seconds: float) -> str:
    minutes = int(seconds // 60)
    remainder = seconds - (minutes * 60)
    second_text = f"{int(remainder):02d}" if remainder.is_integer() else f"{remainder:04.1f}"
    return f"{minutes:02d}:{second_text}"


def director_storyboard_lines(
    director: dict[str, Any], clip: dict[str, Any], beat: dict[str, Any]
) -> list[str]:
    lines = [
        f"- Arc: {_text(director, 'arc')}",
        f"- Why this arc: {_text(director, 'selection_reason')}",
        f"- Hook type: {_text(director, 'hook_type')}",
        f"- Ending: {_text(director, 'ending')}",
        f"- Coverage policy: {_text(director, 'coverage_policy')}",
        f"- Camera variation policy: {_text(director, 'camera_variation_policy')}",
    ]
    if isinstance(clip.get("coverage_exception"), str) and clip["coverage_exception"].strip():
        lines.append(f"- Coverage exception: {canonical_prompt_text(clip['coverage_exception'])}")
    if (
        isinstance(director.get("camera_variation_exception"), str)
        and director["camera_variation_exception"].strip()
    ):
        lines.append(
            f"- Camera variation exception: {canonical_prompt_text(director['camera_variation_exception'])}"
        )
    lines.append(f"- Beat framing: {_text(beat, 'framing')}")
    return lines


def director_video_lines(director: dict[str, Any], clip: dict[str, Any]) -> list[str]:
    lines = [
        f"- Arc: {_text(director, 'arc')}",
        f"- Selection reason: {_text(director, 'selection_reason')}",
        f"- Hook type: {_text(director, 'hook_type')}",
        f"- Ending: {_text(director, 'ending')}",
        f"- Coverage policy: {_text(director, 'coverage_policy')}",
        f"- Camera variation policy: {_text(director, 'camera_variation_policy')}",
    ]
    if isinstance(clip.get("coverage_exception"), str) and clip["coverage_exception"].strip():
        lines.append(f"- Coverage exception: {canonical_prompt_text(clip['coverage_exception'])}")
    if (
        isinstance(director.get("camera_variation_exception"), str)
        and director["camera_variation_exception"].strip()
    ):
        lines.append(
            f"- Camera variation exception: {canonical_prompt_text(director['camera_variation_exception'])}"
        )
    return lines


def motion_video_lines(motion: dict[str, Any]) -> list[str]:
    forbidden = motion.get("forbidden_motion")
    forbidden_text = (
        "; ".join(canonical_prompt_text(item) for item in forbidden)
        if isinstance(forbidden, list)
        else ""
    )
    return [
        f"Camera policy: {_text(motion, 'camera_policy')}",
        f"Opening state: {_text(motion, 'opening_state')}",
        f"Closing state: {_text(motion, 'closing_state')}",
        f"Transition out: {_text(motion, 'transition_out')}",
        f"Closing hold: {motion.get('closing_hold_seconds')} seconds with no new object, cut, zoom, or text mutation.",
        f"Max simultaneous actions: {motion.get('max_simultaneous_actions')}",
        f"Forbidden motion: {forbidden_text}",
    ]


def video_beat_lines(
    beat: dict[str, Any], *, director_active: bool, craft_active: bool
) -> list[str]:
    motion = beat.get("motion") if isinstance(beat.get("motion"), dict) else {}
    lines = [
        f"### [{format_timestamp(float(beat['start']))}–{format_timestamp(float(beat['end']))}] On phrase: {_text(beat, 'anchor')}",
        f"- Storyboard target: {_text(beat, 'visual')}",
        f"- Layer group: {_text(motion, 'layer_group')}",
        f"- Entry: {_text(motion, 'entry')}",
        f"- Action: {_text(motion, 'action')}",
        f"- Settle: {_text(motion, 'settle')}",
        f"- Energy: {_text(motion, 'energy')}",
    ]
    if director_active:
        lines.append(f"- Framing: {_text(beat, 'framing')}")
    if craft_active:
        depth = beat.get("depth_plan") if isinstance(beat.get("depth_plan"), dict) else {}
        lines.extend(
            f"- Depth {field.replace('_', ' ')}: {_text(depth, field)}"
            for field in DEPTH_PLAN_FIELDS
        )
    return lines


def craft_storyboard_lines(
    paper_mechanism: dict[str, Any], depth_plan: dict[str, Any]
) -> list[str]:
    return [
        f"- {CRAFT_LOCK}",
        f"- Clip mechanism: {_text(paper_mechanism, 'type')}",
        *[
            f"- Mechanism {field.replace('_', ' ')}: {_text(paper_mechanism, field)}"
            for field in PAPER_MECHANISM_FIELDS
        ],
        *[
            f"- Depth {field.replace('_', ' ')}: {_text(depth_plan, field)}"
            for field in DEPTH_PLAN_FIELDS
        ],
        *[f"- Craft avoid: {rule}" for rule in craft_negative_rules()],
    ]


def craft_video_lines(paper_mechanism: dict[str, Any]) -> list[str]:
    return [
        f"- {CRAFT_LOCK}",
        f"- Type: {_text(paper_mechanism, 'type')}",
        *[
            f"- {field.replace('_', ' ').title()}: {_text(paper_mechanism, field)}"
            for field in PAPER_MECHANISM_FIELDS
        ],
        PAPER_CONTACT_RULE,
        *[f"- Craft avoid: {rule}" for rule in craft_negative_rules()],
    ]


def material_storyboard_lines(style: dict[str, Any]) -> list[str]:
    negatives = style.get("negative_prompt")
    negative_text = (
        ", ".join(canonical_prompt_text(item) for item in negatives)
        if isinstance(negatives, list)
        else ""
    )
    return [
        MATERIAL_PROVENANCE_LOCK,
        MATERIAL_SUBSTITUTION_LOCK,
        f"- {MATERIAL_PROVENANCE_LOCK}",
        f"- {MATERIAL_SUBSTITUTION_LOCK}",
        STORYBOARD_MATERIAL_RULE,
        f"Avoid: {negative_text}",
    ]


def material_video_lines(style: dict[str, Any]) -> list[str]:
    negatives = style.get("negative_prompt")
    negative_text = (
        "; ".join(canonical_prompt_text(item) for item in negatives)
        if isinstance(negatives, list)
        else ""
    )
    return [
        MATERIAL_PROVENANCE_LOCK,
        MATERIAL_SUBSTITUTION_LOCK,
        VIDEO_MATERIAL_RULE,
        f"- {MATERIAL_SUBSTITUTION_LOCK}",
        f"- Registered theme avoid: {negative_text}",
    ]


def storyboard_replay_contract_lines(
    data: dict[str, Any], clip: dict[str, Any], beat: dict[str, Any]
) -> list[str]:
    style = data.get("style") if isinstance(data.get("style"), dict) else {}
    lines: list[str] = []
    if director_contract_active(data) and isinstance(data.get("director"), dict):
        lines.extend([DIRECTOR_LOCK, *director_storyboard_lines(data["director"], clip, beat)])
    if craft_profile_active(style) and isinstance(clip.get("paper_mechanism"), dict):
        depth = beat.get("depth_plan") if isinstance(beat.get("depth_plan"), dict) else {}
        lines.extend([CRAFT_LOCK, *craft_storyboard_lines(clip["paper_mechanism"], depth)])
    gate = data.get("production_gate")
    if isinstance(gate, dict) and gate.get("material_provenance_required") is True:
        lines.extend(material_storyboard_lines(style))
    if isinstance(beat.get("start"), (int, float)) and isinstance(beat.get("end"), (int, float)):
        lines.extend(
            [
                f"Beat: {float(beat['start']):.2f}-{float(beat['end']):.2f}s, narration anchor: “{_text(beat, 'anchor')}”",
                f"Frozen visual moment: {_text(beat, 'visual')}",
            ]
        )
    return lines


def video_replay_contract_lines(data: dict[str, Any], clip: dict[str, Any]) -> list[str]:
    style = data.get("style") if isinstance(data.get("style"), dict) else {}
    director_active = director_contract_active(data)
    craft_active = craft_profile_active(style)
    section_headings = ["## Delivery lock"]
    if data.get("schema_version") == "1.6":
        section_headings.append("## Theme distinctiveness lock")
    section_headings.extend(["## Approved storyboard references", "## Narration lock"])
    if director_active:
        section_headings.append("## Director plan")
    section_headings.append("## Motion contract")
    if craft_active:
        section_headings.append("## Papercraft mechanism")
    section_headings.extend(
        ["## Beat-by-beat animation", "## Continuity and finishing rules"]
    )
    lines: list[str] = [*section_headings, MOTION_LOCK]
    motion = clip.get("motion_contract")
    if isinstance(motion, dict):
        lines.extend(motion_video_lines(motion))
    if director_active and isinstance(data.get("director"), dict):
        lines.extend([DIRECTOR_LOCK, *director_video_lines(data["director"], clip)])
    if craft_active and isinstance(clip.get("paper_mechanism"), dict):
        lines.extend([CRAFT_LOCK, *craft_video_lines(clip["paper_mechanism"])])
    gate = data.get("production_gate")
    if isinstance(gate, dict) and gate.get("material_provenance_required") is True:
        lines.extend(material_video_lines(style))
    beats = clip.get("beats")
    if isinstance(beats, list):
        for beat in beats:
            if isinstance(beat, dict):
                lines.extend(
                    video_beat_lines(
                        beat,
                        director_active=director_active,
                        craft_active=craft_active,
                    )
                )
    storyboard = data.get("storyboard") if isinstance(data.get("storyboard"), dict) else {}
    text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
    if text_mode in {ACTIVE_TEXT_MODE, "integrated-exact"} and clip_has_text(clip):
        resolved_text_language = resolve_text_language(data)
        lines.extend(
            [
                f"- {DECLARED_TEXT_PRECEDENCE_LOCK}: {DECLARED_TEXT_PRECEDENCE_RULE}",
                f"- TEXT_PRESERVATION_LOCK:{resolved_text_language}: preserve every approved text pixel exactly.",
                "- Treat all approved text cards as rigid artwork. They may translate with their paper layer, but letters, glyphs, spelling, punctuation, capitalization, line breaks, and bilingual pair order must never morph, redraw, dissolve, mirror, or regenerate.",
                "- Approved exact text by beat:",
            ]
        )
        if isinstance(beats, list):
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
    return lines


def missing_exact_lines(prompt: str, expected: list[str]) -> list[str]:
    actual = {line.rstrip() for line in prompt.splitlines()}
    return [line for line in expected if line.rstrip() not in actual]


def _contract_prefix(line: str) -> str | None:
    stripped = line.strip()
    if stripped.startswith("### ["):
        return "### ["
    if re.fullmatch(r"## [^\n]+", stripped):
        return "## canonical-section"
    stripped = re.sub(r"^(?:>\s*)+", "", stripped)
    stripped = re.sub(r"^#{1,6}\s+", "", stripped)
    stripped = re.sub(r"^(?:[-+*•]\s+|\d+[.)]\s+)", "", stripped, count=1)
    match = re.match(r"([A-Za-z][A-Za-z0-9 _-]*):", stripped)
    if not match:
        return None
    normalized = re.sub(r"\s+", " ", match.group(1).strip()).casefold()
    return f"{normalized}:"


def conflicting_contract_lines(prompt: str, expected: list[str]) -> list[str]:
    """Reject duplicate/stale lines sharing a canonical label or lock namespace."""
    expected_lines = [line.rstrip() for line in expected]
    actual_lines = [line.rstrip() for line in prompt.splitlines()]
    expected_prefixes = {
        prefix for line in expected_lines if (prefix := _contract_prefix(line)) is not None
    }
    violations: list[str] = []
    for prefix in sorted(expected_prefixes):
        expected_sequence = [
            line for line in expected_lines if _contract_prefix(line) == prefix
        ]
        actual_sequence = [
            line for line in actual_lines if _contract_prefix(line) == prefix
        ]
        if prefix in {"## canonical-section", "### ["}:
            mismatch = actual_sequence != expected_sequence
        else:
            mismatch = Counter(actual_sequence) != Counter(expected_sequence)
        if mismatch:
            violations.append(f"conflicting or duplicate contract prefix {prefix}")

    lock_pattern = re.compile(r"\b([A-Z][A-Z0-9_]*_LOCK):([A-Za-z0-9._-]+)")
    expected_locks = lock_pattern.findall("\n".join(expected_lines))
    lock_names = {name for name, _ in expected_locks}
    actual_locks = lock_pattern.findall(prompt)
    for name in sorted(lock_names):
        expected_group = Counter(pair for pair in expected_locks if pair[0] == name)
        actual_group = Counter(pair for pair in actual_locks if pair[0] == name)
        if actual_group != expected_group:
            violations.append(f"conflicting or duplicate lock namespace {name}")
    return violations


def narration_block_violations(
    prompt: str, voiceover: Any, *, director_active: bool
) -> list[str]:
    if not isinstance(voiceover, str) or not voiceover.strip():
        return ["narration contract is empty"]
    violations: list[str] = []
    marker = "## Narration lock\n\n"
    marker_index = prompt.find(marker)
    if marker_index < 0:
        return [
            "narration lock heading must occur exactly once",
            "verbatim narration block is stale or missing",
        ]
    content_start = marker_index + len(marker)
    expected_narration = voiceover.strip()
    content_end = content_start + len(expected_narration)
    outside_expected_content = prompt[:content_start] + prompt[content_end:]
    headings = re.findall(r"(?m)^## Narration lock[ \t]*$", outside_expected_content)
    if len(headings) != 1:
        violations.append("narration lock heading must occur exactly once")
    expected_boundary = (
        "\n\n## Director plan\n" if director_active else "\n\n## Motion contract\n"
    )
    if not prompt.startswith(expected_narration, content_start) or not prompt.startswith(
        expected_boundary, content_end
    ):
        violations.append("verbatim narration block is stale or missing")
    return violations
