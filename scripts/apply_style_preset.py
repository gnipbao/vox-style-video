#!/usr/bin/env python3
"""Apply a legacy topic style or a schema 1.6 topic-content adapter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from text_policy import ACTIVE_TEXT_MODE, ALLOWED_TEXT_LANGUAGES, beat_has_text, resolve_text_language
from theme_presets import render_narrator_contract, resolve_theme


RATIO_SETTINGS = {
    "9:16": {"orientation": "vertical", "target_resolution": {"width": 1080, "height": 1920}},
    "16:9": {"orientation": "horizontal", "target_resolution": {"width": 1920, "height": 1080}},
}
TEXT_LANGUAGES = tuple(sorted(ALLOWED_TEXT_LANGUAGES))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Source schema 1.4, 1.5, or 1.6 project.json")
    parser.add_argument("--preset", required=True, help="Built-in preset id from assets/style-presets/registry.json")
    parser.add_argument("--aspect-ratio", required=True, choices=sorted(RATIO_SETTINGS))
    parser.add_argument(
        "--text-mode",
        choices=("keep", ACTIVE_TEXT_MODE, "integrated-exact"),
        default="keep",
        help="Keep the project's active text mode or select adaptive integrated typography",
    )
    parser.add_argument(
        "--text-language",
        choices=("keep", *TEXT_LANGUAGES),
        default="keep",
        help="Keep the storyboard text language, infer it automatically, or set Chinese, English, or bilingual text",
    )
    parser.add_argument("--output", required=True, type=Path, help="New project JSON path")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def load_object(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"{label} does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid {label} JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label} root must be an object")
    return value


def main() -> int:
    args = parse_args()
    source = args.project.expanduser().resolve()
    output = args.output.expanduser().resolve()
    preset_dir = Path(__file__).resolve().parent.parent / "assets" / "style-presets"

    try:
        project = load_object(source, "project")
        if project.get("schema_version") not in {"1.4", "1.5", "1.6"}:
            raise ValueError("built-in topic presets require schema_version '1.4', '1.5', or '1.6'")
        registry = load_object(preset_dir / "registry.json", "preset registry")
        records = registry.get("presets")
        if not isinstance(records, list):
            raise ValueError("preset registry must contain a presets array")
        record = next(
            (item for item in records if isinstance(item, dict) and item.get("id") == args.preset),
            None,
        )
        if record is None:
            available = sorted(str(item.get("id")) for item in records if isinstance(item, dict))
            raise ValueError(f"unknown preset {args.preset!r}; available: {available}")
        supported = record.get("supported_aspect_ratios", [])
        if args.aspect_ratio not in supported:
            raise ValueError(f"preset {args.preset!r} does not support {args.aspect_ratio}")
        preset_path = preset_dir / str(record.get("path", ""))
        preset = load_object(preset_path, "preset")
        preset_style = preset.get("style")
        if not isinstance(preset_style, dict):
            raise ValueError("preset.style must be an object")

        project_data = project.get("project")
        storyboard = project.get("storyboard")
        style = project.get("style")
        clips = project.get("clips")
        if not all(isinstance(value, dict) for value in (project_data, storyboard, style)):
            raise ValueError("project, storyboard and style must be objects")
        if not isinstance(clips, list) or not clips:
            raise ValueError("clips must be a non-empty array")
        generation_mode = storyboard.get("generation_mode", "one-image-per-beat")
        for clip in clips:
            if not isinstance(clip, dict):
                raise ValueError("every clip must be an object")
            beats = clip.get("beats", [])
            frames = clip.get("storyboard_frames", [])
            if not isinstance(beats, list) or not isinstance(frames, list):
                raise ValueError("every clip must contain beats and storyboard_frames arrays")
            if generation_mode == "first-last-per-clip":
                indices = [frame.get("beat_index") for frame in frames if isinstance(frame, dict)]
                if len(beats) < 2 or len(frames) != 2 or indices != [0, len(beats) - 1]:
                    raise ValueError("first-last-per-clip projects require exactly opening and closing frames")
            elif len(frames) != len(beats):
                raise ValueError("one-image-per-beat projects require one storyboard frame per beat")

        project_data["aspect_ratio"] = args.aspect_ratio
        project_data.update(RATIO_SETTINGS[args.aspect_ratio])
        if project.get("schema_version") == "1.6":
            style["topic_adapter_id"] = args.preset
            style["topic_adapter_reason"] = preset_style.get("topic_selection_reason", "")
            for field in ("topic_motifs", "topic_avoid", "subject_treatment"):
                if field in preset_style:
                    style[field] = preset_style[field]
            if not style.get("theme_prompt_signature"):
                raise ValueError("schema 1.6 requires a registered shared theme before applying a topic adapter")
            resolved_theme = resolve_theme(str(style.get("theme_id")), "full-explainer", args.aspect_ratio)
            style["composition_by_aspect_ratio"] = resolved_theme["style"]["composition_by_aspect_ratio"]
            style["composition"] = resolved_theme["style"]["composition"]
            style["narration_profile_id"] = resolved_theme["narration_profile"]["id"]
            style["narration_prompt_signature"] = resolved_theme["narration_profile"]["prompt_signature"]
            style["narrator"] = render_narrator_contract(resolved_theme)
            if "theme" in style:
                style["theme"] = resolved_theme["style"]
        else:
            style.update(preset_style)
            style["core_style_id"] = "vox-editorial-core-v1"
            style["core_prompt_signature"] = "VOX_CORE_LOCK:vox-editorial-core-v1"
            style["topic_style_id"] = args.preset
            style["topic_prompt_signature"] = f"TOPIC_STYLE_LOCK:{args.preset}"
            style["topic_selection_mode"] = "auto-from-brief"
            style_id = f"vox-editorial-core-v1--{args.preset}"
            style["style_id"] = style_id
            style["prompt_signature"] = f"STYLE_LOCK:{style_id}"
            compositions = style.get("composition_by_aspect_ratio")
            if not isinstance(compositions, dict) or not isinstance(compositions.get(args.aspect_ratio), str):
                raise ValueError(f"preset is missing composition_by_aspect_ratio[{args.aspect_ratio!r}]")
            style["composition"] = compositions[args.aspect_ratio]

        if generation_mode == "first-last-per-clip":
            storyboard["reference_pack_mode"] = "first-last"
        if args.text_mode != "keep":
            storyboard["text_mode"] = args.text_mode
        elif storyboard.get("text_mode") in {None, "post-deterministic"}:
            storyboard["text_mode"] = ACTIVE_TEXT_MODE
        if args.text_language != "keep":
            storyboard["text_language"] = args.text_language
        elif "text_language" not in storyboard:
            storyboard["text_language"] = "auto"
        if storyboard["text_mode"] == ACTIVE_TEXT_MODE and not any(
            beat_has_text(beat) for clip in clips for beat in clip["beats"]
        ):
            raise ValueError(
                "adaptive-integrated requires onscreen_text plus text_layout on at least one content-bearing beat"
            )
        if storyboard["text_mode"] == "integrated-exact":
            if storyboard.get("text_language") not in TEXT_LANGUAGES:
                raise ValueError("integrated-exact requires a supported text language")
            for clip in clips:
                for beat in clip["beats"]:
                    if not beat.get("onscreen_text"):
                        raise ValueError(
                            "integrated-exact requires onscreen_text on every beat; add exact strings before applying"
                        )

        if output.exists() and not args.overwrite:
            raise ValueError(f"output exists; pass --overwrite to replace it: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "output": str(output),
                "preset": args.preset,
                "preset_role": "topic-content-adapter" if project.get("schema_version") == "1.6" else "legacy-topic-style",
                "aspect_ratio": args.aspect_ratio,
                "reference_pack_mode": project["storyboard"].get("reference_pack_mode"),
                "text_mode": project["storyboard"]["text_mode"],
                "text_language": project["storyboard"].get("text_language"),
                "text_language_resolved": resolve_text_language(project),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
