#!/usr/bin/env python3
"""Apply one registered visual theme to any supported Vox track."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from theme_presets import available_theme_ids, render_narrator_contract, resolve_theme


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--theme", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--selection-mode",
        choices=("auto-from-brief", "user-selected", "series-locked"),
        default="user-selected",
        help="Record how a full-explainer theme was chosen.",
    )
    parser.add_argument("--selection-reason", help="Optional full-explainer theme-selection rationale.")
    parser.add_argument(
        "--preserve-item-palettes",
        action="store_true",
        help="For B-roll, keep semantic per-item colors instead of syncing them to the selected theme.",
    )
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def load_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"manifest does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("manifest root must be an object")
    return value


def detect_track(data: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    project = data.get("project")
    pack = data.get("pack")
    style = data.get("style")
    if not isinstance(style, dict):
        raise ValueError("manifest.style must be an object")
    if isinstance(project, dict) and project.get("mode") == "a-roll":
        return "a-roll", str(project.get("aspect_ratio", "")), style
    if isinstance(project, dict) and project.get("mode") == "c-roll":
        return "c-roll", str(project.get("aspect_ratio", "")), style
    if isinstance(project, dict) and project.get("mode") == "faceless":
        return "full-explainer", str(project.get("aspect_ratio", "")), style
    if isinstance(pack, dict) and pack.get("mode") == "b-roll-template":
        return "b-roll-template", str(pack.get("aspect_ratio", "")), style
    raise ValueError("manifest must be an A-roll, B-roll, C-roll, or full-explainer project")


def apply_full_explainer_theme(
    style: dict[str, Any],
    record: dict[str, Any],
    schema_version: Any,
    selection_mode: str,
    selection_reason: str | None,
) -> None:
    """Make the shared theme the visual layer while keeping topic motifs as content slots."""

    resolved = record["style"]
    theme_id = record["id"]
    if schema_version == "1.6":
        style_id = f"vox-editorial-core-v1--{theme_id}"
        style["style_id"] = style_id
        style["prompt_signature"] = f"STYLE_LOCK:{style_id}"
        style["core_style_id"] = "vox-editorial-core-v1"
        style["core_prompt_signature"] = "VOX_CORE_LOCK:vox-editorial-core-v1"
    style["theme_selection_mode"] = selection_mode
    style["theme_selection_reason"] = selection_reason or (
        f"Selected the registered {theme_id} art direction while preserving topic-specific evidence objects."
    )
    style["visual_identity"] = (
        f"{resolved['idiom']} inside an original claim-first editorial information system"
    )
    style["palette"] = resolved["palette"]
    style["paper"] = "; ".join(resolved["materials"])
    style["halftone"] = resolved["finish"]
    style["composition_by_aspect_ratio"] = resolved["composition_by_aspect_ratio"]
    style["composition"] = resolved["composition"]
    style["typography_policy"] = resolved["typography_policy"]
    style["theme_distinctiveness"] = resolved["distinctiveness"]
    style["motion_grammar"] = resolved["motion_grammar"]
    style["negative_prompt"] = resolved["negative_prompt"]
    narration = record["narration_profile"]
    style["narration_profile_id"] = narration["id"]
    style["narration_prompt_signature"] = narration["prompt_signature"]
    style["narrator"] = render_narrator_contract(record)


def main() -> int:
    args = parse_args()
    source = args.manifest.expanduser().resolve()
    output = args.output.expanduser().resolve()
    try:
        data = load_object(source)
        track, aspect_ratio, style = detect_track(data)
        record = resolve_theme(args.theme, track, aspect_ratio)
        style["theme_registry_version"] = "1.0"
        style["theme_distinctiveness_contract_version"] = "1.0"
        style["theme_id"] = record["id"]
        style["theme_prompt_signature"] = record["style"]["prompt_signature"]
        style["theme"] = record["style"]

        if track == "full-explainer":
            apply_full_explainer_theme(
                style,
                record,
                data.get("schema_version"),
                args.selection_mode,
                args.selection_reason,
            )

        if track == "b-roll-template" and not args.preserve_item_palettes:
            palette = record["style"]["palette"]
            for item in data.get("items", []):
                if isinstance(item, dict):
                    item["palette"] = {
                        "background_hex": palette[0],
                        "accent_colors": palette[1:5],
                    }

        if output.exists() and not args.overwrite:
            raise ValueError(f"output exists; pass --overwrite to replace it: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "output": str(output),
                "track": track,
                "theme": args.theme,
                "aspect_ratio": aspect_ratio,
                "available_themes": available_theme_ids(track, aspect_ratio),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
