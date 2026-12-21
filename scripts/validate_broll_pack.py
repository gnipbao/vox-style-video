#!/usr/bin/env python3
"""Validate a manual-guided Vox editorial B-roll pack and its gate state."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

from theme_presets import verify_embedded_theme


RATIO_RESOLUTIONS = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "3:4": (1080, 1440),
}
SCHEMA_VERSIONS = {"1.0", "1.1", "1.2"}
NARRATIVE_SCHEMA_VERSIONS = {"1.1", "1.2"}
NARRATIVE_ARCS = {"timeline", "how_it_works", "pas", "bab", "man_in_hole"}
FACT_STATUSES = {"verified", "user-provided", "uncertain", "metaphor-only"}
METAPHOR_STATUSES = {"planned", "approved", "revision-needed"}
STILL_STATUSES = {"planned", "approved", "revision-needed"}
VIDEO_STATUSES = {"planned", "approved", "revision-needed", "accepted"}
PLACEHOLDER_MARKERS = ("replace with", "untitled", "foundation object", "main subject", "connector")
HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to broll-pack.json")
    parser.add_argument("--stage", choices=("gate1", "gate2", "gate3", "deliver"), default="gate1")
    return parser.parse_args()


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def safe_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    path = Path(value)
    return not path.is_absolute() and ".." not in path.parts


def has_placeholder(value: Any) -> bool:
    if isinstance(value, str):
        lowered = value.lower()
        return any(marker in lowered for marker in PLACEHOLDER_MARKERS)
    if isinstance(value, list):
        return any(has_placeholder(item) for item in value)
    return False


def is_nonempty_regular_project_file(base: Path, path: Path) -> bool:
    try:
        resolved_base = base.resolve(strict=True)
        resolved_path = path.resolve(strict=True)
        return (
            resolved_path.is_relative_to(resolved_base)
            and not path.is_symlink()
            and path.is_file()
            and path.stat().st_size > 0
        )
    except OSError:
        return False


def artifact_path_within_root(base: Path, value: Any, root_value: Any) -> bool:
    if not safe_relative_path(value) or not safe_relative_path(root_value):
        return False
    relative = Path(value)
    root_relative = Path(root_value)
    if not relative.is_relative_to(root_relative):
        return False
    try:
        resolved_base = base.resolve(strict=True)
        resolved_root = (base / root_relative).resolve(strict=False)
        resolved_path = (base / relative).resolve(strict=False)
        return (
            resolved_root.is_relative_to(resolved_base)
            and resolved_path.is_relative_to(resolved_root)
            and not (base / relative).is_symlink()
        )
    except OSError:
        return False


def canonical_path_key(path: Path) -> str:
    return unicodedata.normalize("NFC", str(path.resolve(strict=False))).casefold()


def read_required_qa(
    base: Path,
    value: Any,
    ids: list[str],
    label: str,
    decision_field: str,
    decision_value: str,
    errors: list[str],
) -> None:
    if not safe_relative_path(value):
        return
    candidate = base / Path(value)
    if not is_nonempty_regular_project_file(base, candidate):
        errors.append(f"{label} must exist as a non-empty regular file: {value}")
        return
    try:
        text = candidate.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        errors.append(f"{label} must be readable UTF-8 decision evidence: {exc}")
        return
    invalid_ids: list[str] = []
    for item_id in ids:
        decisions = re.findall(
            rf"(?m)^\s*(?:[-*]\s*)?{re.escape(item_id)}\s*:\s*"
            rf"{re.escape(decision_field)}\s*=\s*([A-Za-z][A-Za-z0-9_-]*)\s*$",
            text,
        )
        if decisions != [decision_value]:
            invalid_ids.append(item_id)
    if invalid_ids:
        errors.append(
            f"{label} must contain exactly one terminal '<id>: "
            f"{decision_field}={decision_value}' decision for every approved item, with no "
            f"duplicate or conflicting decision: {invalid_ids}"
        )


def parse_rate(value: Any) -> float | None:
    if not isinstance(value, str) or not value or value == "0/0":
        return None
    try:
        numerator, denominator = value.split("/", 1)
        result = float(numerator) / float(denominator)
        return result if math.isfinite(result) and result > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def probe_visual(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("ffprobe is required to validate B-roll evidence")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-count_frames",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    streams = payload.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    if not isinstance(video, dict):
        raise ValueError("no decodable visual stream")
    width = video.get("width")
    height = video.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError("invalid visual dimensions")
    duration_value = payload.get("format", {}).get("duration") or video.get("duration")
    duration = None
    if duration_value not in (None, "N/A"):
        duration = float(duration_value)
        if not math.isfinite(duration) or duration <= 0:
            duration = None
    frame_count_value = video.get("nb_read_frames")
    try:
        frame_count = int(frame_count_value)
    except (TypeError, ValueError):
        frame_count = None
    return {
        "width": width,
        "height": height,
        "duration_seconds": duration,
        "fps": parse_rate(video.get("avg_frame_rate")),
        "codec": video.get("codec_name"),
        "format_name": payload.get("format", {}).get("format_name"),
        "frame_count": frame_count,
        "audio_present": any(stream.get("codec_type") == "audio" for stream in streams),
    }


def validate_image_evidence(
    base: Path,
    value: Any,
    expected_ratio: float | None,
    label: str,
    errors: list[str],
) -> None:
    if not safe_relative_path(value):
        return
    candidate = base / Path(value)
    if not is_nonempty_regular_project_file(base, candidate):
        return
    try:
        metadata = probe_visual(candidate)
        suffix = candidate.suffix.casefold()
        expected_codec = "png" if suffix == ".png" else "mjpeg" if suffix in {".jpg", ".jpeg"} else None
        expected_format = "png_pipe" if suffix == ".png" else "jpeg_pipe" if suffix in {".jpg", ".jpeg"} else None
        if (
            expected_codec is None
            or metadata.get("codec") != expected_codec
            or metadata.get("format_name") != expected_format
            or metadata.get("frame_count") != 1
            or metadata.get("duration_seconds") is not None
            or metadata.get("audio_present")
        ):
            errors.append(f"{label} must be a single PNG/JPEG still image, not timed media: {value}")
        if expected_ratio is not None and abs(metadata["width"] / metadata["height"] - expected_ratio) > 0.02:
            errors.append(f"{label} does not match the pack aspect ratio: {value}")
    except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        errors.append(f"{label} is not decodable visual evidence: {value} ({exc})")


def validate_video_evidence(
    base: Path,
    value: Any,
    target_resolution: Any,
    delivery: dict[str, Any],
    expected_duration: float,
    label: str,
    errors: list[str],
) -> None:
    if not safe_relative_path(value):
        return
    candidate = base / Path(value)
    if not is_nonempty_regular_project_file(base, candidate):
        return
    try:
        metadata = probe_visual(candidate)
        if isinstance(target_resolution, dict):
            expected_dimensions = (target_resolution.get("width"), target_resolution.get("height"))
            if (metadata["width"], metadata["height"]) != expected_dimensions:
                errors.append(
                    f"{label} is {metadata['width']}x{metadata['height']}, expected "
                    f"{expected_dimensions[0]}x{expected_dimensions[1]}: {value}"
                )
        duration = metadata.get("duration_seconds")
        if duration is None or abs(float(duration) - expected_duration) > 0.35:
            errors.append(f"{label} duration does not match {expected_duration:g}s within 0.35s: {value}")
        expected_fps = delivery.get("fps")
        if is_number(expected_fps) and (
            metadata.get("fps") is None or abs(float(metadata["fps"]) - float(expected_fps)) > 0.1
        ):
            errors.append(f"{label} frame rate does not match {expected_fps} fps: {value}")
        if metadata.get("codec") != delivery.get("codec"):
            errors.append(f"{label} codec does not match {delivery.get('codec')!r}: {value}")
        if delivery.get("audio") == "none" and metadata.get("audio_present"):
            errors.append(f"{label} must not contain an audio stream: {value}")
    except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        errors.append(f"{label} is not decodable video evidence: {value} ({exc})")


def read_object(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"B-roll pack does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValueError("B-roll pack root must be an object")
    return data


def main() -> int:
    args = parse_args()
    path = args.project.expanduser().resolve()
    base = path.parent
    errors: list[str] = []
    warnings: list[str] = []

    try:
        data = read_object(path)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    schema_version = data.get("schema_version")
    required_roots = ["schema_version", "pack", "generation", "delivery", "style", "handoff", "items"]
    if schema_version in NARRATIVE_SCHEMA_VERSIONS:
        required_roots.append("narrative")
    for field in required_roots:
        if field not in data:
            errors.append(f"missing root field: {field}")

    if schema_version not in SCHEMA_VERSIONS:
        errors.append(f"schema_version must be one of {sorted(SCHEMA_VERSIONS)}")

    pack = data.get("pack")
    narrative = data.get("narrative")
    generation = data.get("generation")
    delivery = data.get("delivery")
    style = data.get("style")
    handoff = data.get("handoff")
    items = data.get("items")

    for label, value in (
        ("pack", pack),
        ("generation", generation),
        ("delivery", delivery),
        ("style", style),
        ("handoff", handoff),
    ):
        if not isinstance(value, dict):
            errors.append(f"{label} must be an object")
    if schema_version in NARRATIVE_SCHEMA_VERSIONS and not isinstance(narrative, dict):
        errors.append(f"narrative must be an object for schema {schema_version}")

    if not isinstance(items, list) or not items:
        errors.append("items must be a non-empty array")
        items = []

    if isinstance(pack, dict):
        slug = pack.get("slug")
        if not isinstance(slug, str) or not SAFE_ID.fullmatch(slug):
            errors.append("pack.slug must use lowercase letters, numbers and hyphens")
        for field in ("title", "language"):
            if not isinstance(pack.get(field), str) or not pack[field].strip():
                errors.append(f"pack.{field} must be a non-empty string")
        if pack.get("mode") != "b-roll-template":
            errors.append("pack.mode must be 'b-roll-template'")
        ratio = pack.get("aspect_ratio")
        if ratio not in RATIO_RESOLUTIONS:
            errors.append(f"pack.aspect_ratio must be one of {sorted(RATIO_RESOLUTIONS)}")
        resolution = pack.get("target_resolution")
        if not isinstance(resolution, dict):
            errors.append("pack.target_resolution must be an object")
        elif ratio in RATIO_RESOLUTIONS:
            actual = (resolution.get("width"), resolution.get("height"))
            if actual != RATIO_RESOLUTIONS[ratio]:
                errors.append(
                    f"pack.target_resolution must be {RATIO_RESOLUTIONS[ratio][0]}x{RATIO_RESOLUTIONS[ratio][1]} for {ratio}"
                )
        if has_placeholder(pack.get("title")):
            warnings.append("pack.title still looks like a template placeholder")

    fact_ids: set[str] = set()
    uncertain_fact_ids: set[str] = set()
    if isinstance(narrative, dict):
        if narrative.get("arc") not in NARRATIVE_ARCS:
            errors.append(f"narrative.arc must be one of {sorted(NARRATIVE_ARCS)}")
        central_claim = narrative.get("central_claim")
        if not isinstance(central_claim, str) or not central_claim.strip():
            errors.append("narrative.central_claim must be a non-empty string")
        elif has_placeholder(central_claim):
            warnings.append("narrative.central_claim still looks like a template placeholder")
        if narrative.get("text_policy") != "post-deterministic":
            errors.append("narrative.text_policy must be 'post-deterministic'")
        fact_table = narrative.get("fact_table")
        if not isinstance(fact_table, list):
            errors.append("narrative.fact_table must be an array")
        else:
            for index, fact in enumerate(fact_table):
                label = f"narrative.fact_table[{index}]"
                if not isinstance(fact, dict):
                    errors.append(f"{label} must be an object")
                    continue
                fact_id = fact.get("id")
                if not isinstance(fact_id, str) or not SAFE_ID.fullmatch(fact_id):
                    errors.append(f"{label}.id must use lowercase letters, numbers and hyphens")
                elif fact_id in fact_ids:
                    errors.append(f"duplicate fact id: {fact_id}")
                else:
                    fact_ids.add(fact_id)
                claim = fact.get("claim")
                source = fact.get("source")
                if not isinstance(claim, str) or not claim.strip():
                    errors.append(f"{label}.claim must be a non-empty string")
                elif has_placeholder(claim):
                    warnings.append(f"{label}.claim still looks like a template placeholder")
                if not isinstance(source, str) or not source.strip():
                    errors.append(f"{label}.source must be a non-empty string")
                status = fact.get("status")
                if status not in FACT_STATUSES:
                    errors.append(f"{label}.status must be one of {sorted(FACT_STATUSES)}")
                elif status == "uncertain" and isinstance(fact_id, str):
                    uncertain_fact_ids.add(fact_id)

    if isinstance(generation, dict):
        if generation.get("mode") != "manual-guided":
            errors.append("generation.mode must be 'manual-guided'")
        if generation.get("browser_automation") != "disabled":
            errors.append("generation.browser_automation must be 'disabled'")
        for field in ("provider", "model", "budget_unit"):
            if not isinstance(generation.get(field), str) or not generation[field].strip():
                errors.append(f"generation.{field} must be a non-empty string")
        for field in ("budget", "spent", "cost_per_generation"):
            value = generation.get(field)
            if not is_number(value) or float(value) < 0:
                errors.append(f"generation.{field} must be a finite non-negative number")
        retries = generation.get("retry_allowance")
        if not isinstance(retries, int) or isinstance(retries, bool) or retries < 0:
            errors.append("generation.retry_allowance must be a non-negative integer")
        budget = generation.get("budget")
        spent = generation.get("spent")
        if is_number(budget) and is_number(spent) and float(spent) > float(budget):
            errors.append("generation.spent cannot exceed generation.budget")
        if generation.get("cost_per_generation") == 0:
            warnings.append("generation.cost_per_generation is unset; confirm the visible UI cost before submission")

    if isinstance(delivery, dict):
        duration = delivery.get("duration_seconds")
        if not is_number(duration) or not 1 <= float(duration) <= 10:
            errors.append("delivery.duration_seconds must be between 1 and 10")
        fps = delivery.get("fps")
        if not isinstance(fps, int) or isinstance(fps, bool) or not 1 <= fps <= 120:
            errors.append("delivery.fps must be an integer between 1 and 120")
        if delivery.get("audio") != "none":
            errors.append("delivery.audio must be 'none'")
        if delivery.get("container") != "mp4":
            errors.append("delivery.container must be 'mp4'")
        if not isinstance(delivery.get("codec"), str) or not delivery["codec"].strip():
            errors.append("delivery.codec must be a non-empty string")
        if schema_version in NARRATIVE_SCHEMA_VERSIONS:
            total = delivery.get("total_duration_seconds")
            if not is_number(total) or float(total) < 1:
                errors.append("delivery.total_duration_seconds must be a finite number of at least 1")

    if isinstance(style, dict):
        for field in (
            "base_style_id",
            "broll_style_id",
            "base_prompt_signature",
            "broll_prompt_signature",
            "visual_identity",
        ):
            if not isinstance(style.get(field), str) or not style[field].strip():
                errors.append(f"style.{field} must be a non-empty string")
        for field in ("materials", "motion_grammar", "negative_prompt"):
            value = style.get(field)
            if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
                errors.append(f"style.{field} must be a non-empty string array")
        if schema_version in NARRATIVE_SCHEMA_VERSIONS and isinstance(pack, dict) and pack.get("aspect_ratio") in RATIO_RESOLUTIONS:
            errors.extend(
                verify_embedded_theme(style, "b-roll-template", str(pack["aspect_ratio"]))
            )

    if isinstance(handoff, dict):
        for field in (
            "root",
            "gate1_proposals",
            "gate2_checklist",
            "gate3_jobs",
            "video_generation_guide",
            "gate2_qa",
            "gate3_qa",
        ):
            if not safe_relative_path(handoff.get(field)):
                errors.append(f"handoff.{field} must be a safe project-relative path")
        root_value = handoff.get("root")
        if safe_relative_path(root_value):
            root = Path(root_value)
            for field, value in handoff.items():
                if field != "root" and safe_relative_path(value) and not Path(value).is_relative_to(root):
                    errors.append(f"handoff.{field} must stay under handoff.root")

    handoff_root_value = handoff.get("root") if isinstance(handoff, dict) else None
    claimed_paths: dict[str, str] = {}
    if schema_version == "1.2" and isinstance(handoff, dict):
        for field, value in handoff.items():
            if field == "root" or not safe_relative_path(value):
                continue
            if not artifact_path_within_root(base, value, handoff_root_value):
                errors.append(f"handoff.{field} must resolve under handoff.root without symlink escape")
            resolved = canonical_path_key(base / Path(value))
            claim = f"handoff.{field}"
            owner = claimed_paths.get(resolved)
            if owner is not None and owner != claim:
                errors.append(f"handoff path collision between {owner} and {claim}: {value}")
            else:
                claimed_paths[resolved] = claim

    ids: set[str] = set()
    metaphor_approved = 0
    still_approved = 0
    video_accepted = 0
    still_approved_ids: list[str] = []
    video_accepted_ids: list[str] = []
    total_item_duration = 0.0
    for index, item in enumerate(items):
        label = f"items[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label} must be an object")
            continue
        item_id = item.get("id")
        if not isinstance(item_id, str) or not SAFE_ID.fullmatch(item_id):
            errors.append(f"{label}.id must use lowercase letters, numbers and hyphens")
        elif item_id in ids:
            errors.append(f"duplicate item id: {item_id}")
        else:
            ids.add(item_id)
            label = item_id

        item_duration = item.get("duration_seconds", delivery.get("duration_seconds") if isinstance(delivery, dict) else None)
        if not is_number(item_duration) or not 1 <= float(item_duration) <= 10:
            errors.append(f"{label}.duration_seconds must be between 1 and 10")
            item_duration = 0
        else:
            total_item_duration += float(item_duration)
            if (
                schema_version in NARRATIVE_SCHEMA_VERSIONS
                and isinstance(pack, dict)
                and pack.get("aspect_ratio") == "9:16"
                and not 3 <= float(item_duration) <= 5
            ):
                warnings.append(
                    f"{label}.duration_seconds is outside the recommended 3–5 second vertical visual-change rhythm"
                )

        if schema_version in NARRATIVE_SCHEMA_VERSIONS:
            if not isinstance(item.get("narrative_role"), str) or not item["narrative_role"].strip():
                errors.append(f"{label}.narrative_role must be a non-empty string")
            fact_refs = item.get("fact_refs")
            if not isinstance(fact_refs, list) or not all(isinstance(value, str) for value in fact_refs):
                errors.append(f"{label}.fact_refs must be a string array")
            else:
                unknown = sorted(set(fact_refs) - fact_ids)
                if unknown:
                    errors.append(f"{label}.fact_refs contains unknown ids: {unknown}")
                uncertain = sorted(set(fact_refs) & uncertain_fact_ids)
                if uncertain:
                    warnings.append(f"{label} references uncertain facts and must visualize uncertainty: {uncertain}")

        for field in ("voiceover", "meaning", "emotion", "visual_thesis", "action_verb"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                errors.append(f"{label}.{field} must be a non-empty string")
            elif has_placeholder(item[field]):
                warnings.append(f"{label}.{field} still looks like a template placeholder")

        objects = item.get("objects")
        valid_objects = (
            isinstance(objects, list)
            and 3 <= len(objects) <= 6
            and all(isinstance(value, str) and value.strip() for value in objects)
        )
        if not valid_objects:
            errors.append(f"{label}.objects must contain 3 to 6 non-empty strings")
        else:
            if schema_version == "1.2" and len(set(objects)) != len(objects):
                errors.append(f"{label}.objects must not contain duplicates")
            if has_placeholder(objects):
                warnings.append(f"{label}.objects still look like template placeholders")
        order = item.get("assembly_order")
        valid_order = (
            isinstance(order, list)
            and 3 <= len(order) <= 6
            and all(isinstance(value, str) and value.strip() for value in order)
        )
        if not valid_order:
            errors.append(f"{label}.assembly_order must contain 3 to 6 non-empty strings")
        else:
            if schema_version == "1.2" and len(set(order)) != len(order):
                errors.append(f"{label}.assembly_order must not contain duplicates")
            if schema_version == "1.2" and valid_objects and set(order) != set(objects):
                missing = sorted(set(objects) - set(order))
                unexpected = sorted(set(order) - set(objects))
                errors.append(
                    f"{label}.assembly_order must contain exactly the approved objects; "
                    f"missing={missing}, unexpected={unexpected}"
                )

        if schema_version in NARRATIVE_SCHEMA_VERSIONS:
            post_text = item.get("post_text")
            if not isinstance(post_text, list):
                errors.append(f"{label}.post_text must be an array")
            else:
                for text_index, overlay in enumerate(post_text):
                    overlay_label = f"{label}.post_text[{text_index}]"
                    if not isinstance(overlay, dict):
                        errors.append(f"{overlay_label} must be an object")
                        continue
                    text = overlay.get("text")
                    start = overlay.get("start_seconds")
                    end = overlay.get("end_seconds")
                    if not isinstance(text, str) or not text.strip():
                        errors.append(f"{overlay_label}.text must be a non-empty string")
                    if not is_number(start) or not is_number(end) or not 0 <= float(start) < float(end) <= float(item_duration):
                        errors.append(f"{overlay_label} timing must fit inside the item duration")

        palette = item.get("palette")
        if not isinstance(palette, dict):
            errors.append(f"{label}.palette must be an object")
        else:
            if not isinstance(palette.get("background_hex"), str) or not HEX_COLOR.fullmatch(palette["background_hex"]):
                errors.append(f"{label}.palette.background_hex must be a six-digit hex color")
            accents = palette.get("accent_colors")
            if not isinstance(accents, list) or not 1 <= len(accents) <= 4 or not all(
                isinstance(value, str) and HEX_COLOR.fullmatch(value) for value in accents
            ):
                errors.append(f"{label}.palette.accent_colors must contain 1 to 4 six-digit hex colors")

        approvals = item.get("approvals")
        if not isinstance(approvals, dict):
            errors.append(f"{label}.approvals must be an object")
            approvals = {}
        metaphor = approvals.get("metaphor")
        still = approvals.get("still")
        video = approvals.get("video")
        if metaphor not in METAPHOR_STATUSES:
            errors.append(f"{label}.approvals.metaphor has an invalid status")
        if still not in STILL_STATUSES:
            errors.append(f"{label}.approvals.still has an invalid status")
        if video not in VIDEO_STATUSES:
            errors.append(f"{label}.approvals.video has an invalid status")
        if still == "approved" and metaphor != "approved":
            errors.append(f"{label} cannot approve the still before the metaphor")
        if video in {"approved", "accepted"} and still != "approved":
            errors.append(f"{label} cannot approve or accept video before the still")
        metaphor_approved += metaphor == "approved"
        still_approved += still == "approved"
        video_accepted += video == "accepted"
        if isinstance(item_id, str) and still == "approved":
            still_approved_ids.append(item_id)
        if isinstance(item_id, str) and video == "accepted":
            video_accepted_ids.append(item_id)

        artifacts = item.get("artifacts")
        if not isinstance(artifacts, dict):
            errors.append(f"{label}.artifacts must be an object")
        else:
            artifact_fields = [
                "visual_spec",
                "still_prompt",
                "approved_still",
                "empty_first_frame",
                "video_prompt",
                "output_video",
                "contact_sheet",
            ]
            if schema_version == "1.2":
                artifact_fields.extend(
                    ["actual_first_frame", "actual_last_frame", "end_frame_comparison"]
                )
            for field in artifact_fields:
                value = artifacts.get(field)
                if not safe_relative_path(value):
                    errors.append(f"{label}.artifacts.{field} must be a safe project-relative path")
                    continue
                if schema_version == "1.2" and not artifact_path_within_root(
                    base, value, handoff_root_value
                ):
                    errors.append(f"{label}.artifacts.{field} must stay under handoff.root")
                if schema_version == "1.2":
                    resolved = canonical_path_key(base / Path(value))
                    owner = claimed_paths.get(resolved)
                    claim = f"{label}.artifacts.{field}"
                    if owner is not None and owner != claim:
                        errors.append(f"artifact path collision between {owner} and {claim}: {value}")
                    else:
                        claimed_paths[resolved] = claim
            if schema_version == "1.2" and args.stage in {"gate3", "deliver"} and still == "approved":
                for field in ("visual_spec", "still_prompt", "approved_still", "empty_first_frame"):
                    value = artifacts.get(field)
                    if safe_relative_path(value):
                        candidate = base / Path(value)
                        if not is_nonempty_regular_project_file(base, candidate):
                            errors.append(
                                f"{label}.artifacts.{field} must exist as a non-empty regular file before Gate 3: {value}"
                            )
                ratio_value = None
                if isinstance(pack, dict) and pack.get("aspect_ratio") in RATIO_RESOLUTIONS:
                    width, height = RATIO_RESOLUTIONS[str(pack["aspect_ratio"])]
                    ratio_value = width / height
                for field in ("approved_still", "empty_first_frame"):
                    validate_image_evidence(
                        base,
                        artifacts.get(field),
                        ratio_value,
                        f"{label}.artifacts.{field}",
                        errors,
                    )
            if schema_version == "1.2" and args.stage == "deliver" and video == "accepted":
                for field in (
                    "video_prompt",
                    "output_video",
                    "contact_sheet",
                    "actual_first_frame",
                    "actual_last_frame",
                    "end_frame_comparison",
                ):
                    value = artifacts.get(field)
                    if safe_relative_path(value):
                        candidate = base / Path(value)
                        if not is_nonempty_regular_project_file(base, candidate):
                            errors.append(
                                f"{label}.artifacts.{field} must exist as non-empty accepted delivery evidence: {value}"
                            )
                for field in (
                    "contact_sheet",
                    "actual_first_frame",
                    "actual_last_frame",
                    "end_frame_comparison",
                ):
                    ratio_value = None
                    if field in {"actual_first_frame", "actual_last_frame"} and isinstance(pack, dict):
                        ratio = pack.get("aspect_ratio")
                        if ratio in RATIO_RESOLUTIONS:
                            width, height = RATIO_RESOLUTIONS[str(ratio)]
                            ratio_value = width / height
                    validate_image_evidence(
                        base,
                        artifacts.get(field),
                        ratio_value,
                        f"{label}.artifacts.{field}",
                        errors,
                    )
                if isinstance(delivery, dict):
                    validate_video_evidence(
                        base,
                        artifacts.get("output_video"),
                        pack.get("target_resolution") if isinstance(pack, dict) else None,
                        delivery,
                        float(item_duration),
                        f"{label}.artifacts.output_video",
                        errors,
                    )

    if args.stage in {"gate2", "gate3", "deliver"} and metaphor_approved == 0:
        errors.append("Gate 2 requires at least one metaphor-approved item")
    if args.stage in {"gate3", "deliver"} and still_approved == 0:
        errors.append("Gate 3 requires at least one still-approved item")
    if args.stage == "deliver" and video_accepted != len(items):
        errors.append("delivery requires every item video to be accepted")
    if schema_version in NARRATIVE_SCHEMA_VERSIONS and isinstance(delivery, dict) and is_number(delivery.get("total_duration_seconds")):
        if not math.isclose(total_item_duration, float(delivery["total_duration_seconds"]), abs_tol=0.01):
            errors.append(
                f"item durations total {total_item_duration:g}s but delivery.total_duration_seconds is {delivery['total_duration_seconds']}s"
            )
    if args.stage in {"gate3", "deliver"} and isinstance(generation, dict):
        cost = generation.get("cost_per_generation")
        budget = generation.get("budget")
        spent = generation.get("spent")
        if not is_number(cost) or float(cost) <= 0:
            errors.append("Gate 3 requires a positive generation.cost_per_generation confirmed from the visible UI")
        elif args.stage == "gate3" and is_number(budget) and is_number(spent):
            call_cost = float(cost)
            pending_base = sum(
                1
                for item in items
                if isinstance(item, dict)
                and isinstance(item.get("approvals"), dict)
                and item["approvals"].get("still") == "approved"
                and item["approvals"].get("video") == "planned"
            )
            started_base = sum(
                1
                for item in items
                if isinstance(item, dict)
                and isinstance(item.get("approvals"), dict)
                and item["approvals"].get("video") in {"approved", "revision-needed", "accepted"}
            )
            repair_pending = any(
                isinstance(item, dict)
                and isinstance(item.get("approvals"), dict)
                and item["approvals"].get("video") == "revision-needed"
                for item in items
            )
            retry_allowance = generation.get("retry_allowance")
            retry_allowance = retry_allowance if isinstance(retry_allowance, int) else 0
            spent_calls = int(math.floor(float(spent) / call_cost + 1e-9))
            retries_used = max(0, spent_calls - started_base)
            remaining_retries = (
                max(0, retry_allowance - retries_used)
                if pending_base > 0 or repair_pending
                else 0
            )
            required_remaining = (pending_base + remaining_retries) * call_cost
            if float(budget) - float(spent) + 1e-9 < required_remaining:
                errors.append(
                    "remaining generation budget cannot cover pending approved base generations "
                    "and unused retries"
                )
    if schema_version == "1.2" and args.stage in {"gate3", "deliver"} and isinstance(handoff, dict):
        read_required_qa(
            base,
            handoff.get("gate2_qa"),
            still_approved_ids,
            "handoff.gate2_qa",
            "still",
            "approved",
            errors,
        )
    if schema_version == "1.2" and args.stage == "deliver" and isinstance(handoff, dict):
        read_required_qa(
            base,
            handoff.get("gate3_qa"),
            video_accepted_ids,
            "handoff.gate3_qa",
            "video",
            "accepted",
            errors,
        )

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "passed",
                "stage": args.stage,
                "items": len(items),
                "metaphor_approved": metaphor_approved,
                "still_approved": still_approved,
                "video_accepted": video_accepted,
                "warnings": len(warnings),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
