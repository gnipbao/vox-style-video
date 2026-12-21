#!/usr/bin/env python3
"""Shared adaptive typography policy for Vox-style full explainers."""

from __future__ import annotations

import json
import re
from typing import Any


ACTIVE_TEXT_MODE = "adaptive-integrated"
LEGACY_TEXT_MODES = {"integrated-exact", "post-deterministic"}
ALLOWED_TEXT_MODES = {ACTIVE_TEXT_MODE, *LEGACY_TEXT_MODES}
EXPLICIT_TEXT_LANGUAGES = {"zh-CN", "en-US", "zh-CN+en-US"}
ALLOWED_TEXT_LANGUAGES = {"auto", *EXPLICIT_TEXT_LANGUAGES}
DECLARED_TEXT_PRECEDENCE_LOCK = "TEXT_CONTRACT_PRECEDENCE:declared-exact-text-v1"
DECLARED_TEXT_PRECEDENCE_RULE = (
    "For explicitly declared onscreen_text on generated frames, this exact-text contract overrides any "
    "theme phrase that says Chinese, figures, labels, or titles must be post-only. The theme controls "
    "typographic appearance, not whether approved text exists. Undeclared text, subtitles, long copy, "
    "and ungenerated middle-beat text remain deterministic post-production typography."
)


def beat_has_text(beat: Any) -> bool:
    if not isinstance(beat, dict):
        return False
    value = beat.get("onscreen_text")
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return bool(value) and all(isinstance(item, str) and item.strip() for item in value)
    if isinstance(value, dict):
        return bool(value) and any(beat_has_text({"onscreen_text": item}) for item in value.values())
    return False


def clip_has_text(clip: Any) -> bool:
    return isinstance(clip, dict) and any(beat_has_text(beat) for beat in clip.get("beats", []))


def _language_marker(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower().replace("_", "-")
    if not normalized:
        return None
    if normalized in {"zh-cn+en-us", "zh+en", "bilingual", "双语", "中英双语", "中英文"}:
        return "zh-CN+en-US"
    if normalized.startswith("zh") or normalized in {"chinese", "中文", "简体中文"}:
        return "zh-CN"
    if normalized.startswith("en") or normalized in {"english", "英文", "英语"}:
        return "en-US"
    return None


def _content_text(project: dict[str, Any]) -> str:
    project_data = project.get("project", {})
    creative = project.get("creative", {})
    clips = project.get("clips", [])
    values: list[Any] = [
        project_data.get("title"),
        creative.get("audience"),
        creative.get("single_claim"),
        creative.get("evidence"),
        creative.get("cta"),
        creative.get("must_say"),
    ]
    values.extend(clip.get("voiceover") for clip in clips if isinstance(clip, dict))
    return json.dumps(values, ensure_ascii=False)


def resolve_text_language(project: dict[str, Any]) -> str:
    """Resolve explicit language first, then project metadata, then content signals."""

    storyboard = project.get("storyboard", {})
    requested = storyboard.get("text_language", "auto") if isinstance(storyboard, dict) else "auto"
    if requested in EXPLICIT_TEXT_LANGUAGES:
        return str(requested)

    project_data = project.get("project", {})
    project_language = project_data.get("language") if isinstance(project_data, dict) else None
    marked = _language_marker(project_language)
    if marked:
        return marked

    content = _content_text(project)
    cjk_count = len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", content))
    latin_count = len(re.findall(r"[A-Za-z]", content))
    if cjk_count >= 8 and latin_count >= 20 and min(cjk_count * 2.5, latin_count) / max(cjk_count * 2.5, latin_count) >= 0.35:
        return "zh-CN+en-US"
    if cjk_count:
        return "zh-CN"
    return "en-US"


def language_typography_rule(text_language: str) -> str:
    if text_language == "zh-CN":
        return (
            "Use bold, highly legible Simplified Chinese typography. Keep every Han glyph upright, complete, "
            "non-mirrored, evenly spaced, and high-contrast."
        )
    if text_language == "en-US":
        return (
            "Use bold, highly legible English editorial typography. Preserve capitalization, spelling, punctuation, "
            "word spacing, and line breaks exactly; keep every Latin letter upright and non-mirrored."
        )
    return (
        "Use a paired bilingual hierarchy: Simplified Chinese as the primary line and its matching English line "
        "directly below at 55–70% of the Chinese size. Keep each pair aligned on one text card; never merge, "
        "translate, swap, or duplicate the two languages. Preserve every Han glyph and Latin letter exactly."
    )
