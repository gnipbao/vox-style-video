#!/usr/bin/env python3
"""Validate a manual-guided Vox-style video project manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from delivery_profiles import EXPECTED_RATIOS, ORIENTATION_RATIOS
from production_profiles import (
    CANONICAL_PROMPT_REPLAY_MODE,
    CRAFT_LOCK,
    CRAFT_MECHANISMS,
    CRAFT_PROFILE_ID,
    DEPTH_PLAN_FIELDS,
    DIRECTOR_ARCS,
    DIRECTOR_CAMERA_VARIATION_POLICY,
    DIRECTOR_CONTRACT_VERSION,
    DIRECTOR_COVERAGE_POLICY,
    DIRECTOR_LOCK,
    ENDING_TYPES,
    FRAMING_TYPES,
    HOOK_TYPES,
    PAPER_MECHANISM_FIELDS,
    PAPER_MECHANISM_POLICY_VALUES,
    craft_contract_fields_present,
    craft_profile_active,
    director_contract_active,
)
from scaffold_storyboard_prompts import render_prompt as render_storyboard_prompt
from scaffold_video_prompts import render_prompt as render_video_prompt
from prompt_contracts import (
    canonical_prompt_text,
    conflicting_contract_lines,
    craft_storyboard_lines,
    craft_video_lines,
    director_storyboard_lines,
    director_video_lines,
    exact_text_block_violations,
    material_storyboard_lines,
    material_video_lines,
    mask_storyboard_exact_text_for_contract_scan,
    mask_video_narration_for_contract_scan,
    missing_exact_lines,
    motion_video_lines,
    narration_block_violations,
    storyboard_replay_contract_lines,
    video_replay_contract_lines,
    video_beat_lines,
)
from text_policy import (
    ACTIVE_TEXT_MODE,
    ALLOWED_TEXT_LANGUAGES,
    ALLOWED_TEXT_MODES,
    DECLARED_TEXT_PRECEDENCE_LOCK,
    EXPLICIT_TEXT_LANGUAGES,
    beat_has_text,
    clip_has_text,
    resolve_text_language,
)
from theme_presets import render_narrator_contract, resolve_theme, verify_embedded_theme


ALLOWED_RATIOS = set(EXPECTED_RATIOS)
ALLOWED_SCHEMA_VERSIONS = {"1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6"}
STORYBOARD_SCHEMA_VERSIONS = {"1.2", "1.3", "1.4", "1.5", "1.6"}
TOPIC_STYLE_SCHEMA_VERSIONS = {"1.3", "1.4", "1.5"}
THEME_STYLE_SCHEMA_VERSIONS = {"1.6"}
MANUAL_HANDOFF_SCHEMA_VERSIONS = {"1.4", "1.5", "1.6"}
MOTION_SCHEMA_VERSIONS = {"1.5", "1.6"}
VOX_CORE_INVARIANTS = [
    "claim-first explanatory storytelling with one dominant idea per scene",
    "asymmetric editorial grids with clear focal hierarchy and protected negative space",
    "layered paper cutouts, restrained print texture, consistent keylines, and shallow directional shadows",
    "maps, charts, arrows, labels, timelines, and visual relationships used as evidence-bearing graphics",
    "a limited palette built from one neutral paper tone, two topic colors, and one high-contrast accent",
    "flat overhead staging, restrained 2.5D parallax, and tactile paper-motion transitions instead of cinematic realism",
    "critical wording, numbers, labels, and calls to action use an explicit per-beat typography contract with exact language and readable hierarchy",
]
LEGACY_VOX_CORE_INVARIANTS = [
    *VOX_CORE_INVARIANTS[:-1],
    "critical wording, numbers, subtitles, and calls to action rendered deterministically in post",
]
ALLOWED_PROVIDERS = {"gemini", "google-flow"}
ALLOWED_STORYBOARD_PROVIDERS = {"gemini", "google-flow", "built-in-imagegen"}
ALLOWED_BUDGET_UNITS = {"credits", "generations"}
OMNI_FLASH_DURATIONS = {4.0, 6.0, 8.0, 10.0}
ALLOWED_REFERENCE_PACK_MODES = {"anchor-plus-beats", "first-last", "three-frame", "three-frame-integrated"}
ALLOWED_STORYBOARD_GENERATION_MODES = {"one-image-per-beat", "first-last-per-clip"}
ALLOWED_STATUSES = {
    "planned",
    "approved",
    "uploading",
    "generating",
    "generated",
    "downloaded",
    "inspected",
    "accepted",
    "repair-needed",
}
STORYBOARD_STATUSES = {
    "planned",
    "approved",
    "generating",
    "generated",
    "inspected",
    "accepted",
    "repair-needed",
}
ALLOWED_CAMERA_POLICIES = {"locked-overhead", "restrained-parallax", "single-axis-push", "static"}
ALLOWED_TRANSITIONS = {"stable-bridge", "editorial-cut", "paper-wipe", "clean-close"}
PLACEHOLDER_MARKERS = ("replace with", "untitled")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to project.json")
    parser.add_argument(
        "--stage",
        choices=("plan", "storyboard", "generate", "assemble"),
        default="plan",
        help="Validation depth",
    )
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except FileNotFoundError as exc:
        raise ValueError(f"project file does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("project root must be a JSON object")
    return value


def resolve_path(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def valid_text_list(value: Any) -> bool:
    return (isinstance(value, str) and bool(value.strip())) or (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, str) and item.strip() for item in value)
    )


def text_item_count(value: Any) -> int:
    return 1 if isinstance(value, str) else len(value)


def validate_onscreen_text(value: Any, text_language: str) -> str | None:
    if text_language == "zh-CN+en-US":
        if not isinstance(value, dict) or set(value) != {"zh-CN", "en-US"}:
            return "must be an object with exactly zh-CN and en-US keys in bilingual mode"
        if not valid_text_list(value["zh-CN"]) or not valid_text_list(value["en-US"]):
            return "must contain non-empty exact strings for both zh-CN and en-US"
        if text_item_count(value["zh-CN"]) != text_item_count(value["en-US"]):
            return "must contain the same number of paired zh-CN and en-US strings"
        return None
    if isinstance(value, dict):
        if set(value) != {text_language}:
            return f"must contain only the {text_language} key"
        value = value[text_language]
    if not valid_text_list(value):
        return f"must contain one or more exact {text_language} strings"
    return None


def is_safe_project_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    path = Path(value)
    return not path.is_absolute() and ".." not in path.parts


def probe_dimensions(path: Path) -> tuple[int, int]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("ffprobe is required to verify storyboard image dimensions")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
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
    if not streams:
        raise ValueError(f"no visual stream found: {path}")
    width = streams[0].get("width")
    height = streams[0].get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError(f"invalid dimensions for {path}")
    return width, height


def probe_media(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("ffprobe is required to verify imported clip media")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    streams = payload.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    if not isinstance(video, dict):
        raise ValueError(f"no video stream found: {path}")
    width = video.get("width")
    height = video.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError(f"invalid video dimensions: {path}")
    duration_value = payload.get("format", {}).get("duration") or video.get("duration")
    duration = float(duration_value)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"invalid video duration: {path}")
    frame_rate = video.get("avg_frame_rate")
    if not isinstance(frame_rate, str) or "/" not in frame_rate:
        raise ValueError(f"invalid video frame rate: {path}")
    try:
        numerator, denominator = frame_rate.split("/", 1)
        parsed_rate = float(numerator) / float(denominator)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"invalid video frame rate: {path}") from exc
    if not math.isfinite(parsed_rate) or parsed_rate <= 0:
        raise ValueError(f"invalid video frame rate: {path}")
    return {
        "width": width,
        "height": height,
        "duration_seconds": duration,
        "avg_frame_rate": frame_rate,
        "audio_present": any(stream.get("codec_type") == "audio" for stream in streams),
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_video_ingest_report(
    report_path: Path,
    base: Path,
    data: dict[str, Any],
    errors: list[str],
    warnings: list[str],
) -> None:
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read video ingest report: {exc}")
        return
    if not isinstance(report, dict):
        errors.append("video ingest report root must be an object")
        return
    report_version = report.get("schema_version")
    if report_version not in {"1.0", "1.1"}:
        errors.append("video ingest report schema_version must be '1.0' or '1.1'")
    if report.get("phase") != "clips":
        errors.append("video ingest report phase must be 'clips'")
    if report.get("technical_status") != "imported":
        errors.append("video ingest report technical_status must be 'imported'")
    if report.get("copied_not_moved") is not True:
        errors.append("video ingest report copied_not_moved must be true")

    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    handoff = data.get("manual_handoff") if isinstance(data.get("manual_handoff"), dict) else {}
    clips = data.get("clips") if isinstance(data.get("clips"), list) else []
    report_items = report.get("items")
    if not isinstance(report_items, list):
        errors.append("video ingest report items must be an array")
        return
    expected_ids = [clip.get("id") for clip in clips if isinstance(clip, dict)]
    actual_ids = [item.get("id") for item in report_items if isinstance(item, dict)]
    if (
        len(actual_ids) != len(report_items)
        or not all(isinstance(item_id, str) for item_id in actual_ids)
        or actual_ids != expected_ids
        or len(set(actual_ids)) != len(actual_ids)
    ):
        errors.append("video ingest report items must bind uniquely to every manifest clip in order")
        return

    expected_ratio = EXPECTED_RATIOS.get(project.get("aspect_ratio"))
    tolerance = handoff.get("duration_tolerance_seconds")
    observed_contracts: set[tuple[Any, Any, Any, Any]] = set()
    for clip, item in zip(clips, report_items, strict=True):
        if not isinstance(clip, dict) or not isinstance(item, dict):
            continue
        clip_id = clip.get("id")
        target_value = clip.get("output_file")
        if item.get("target_file") != target_value:
            errors.append(f"video ingest report target_file does not match {clip_id}.output_file")
        expected_source = f"{clip_id}{Path(str(target_value)).suffix.lower() or '.mp4'}"
        if item.get("source_filename") != expected_source:
            errors.append(f"video ingest report source_filename does not match filename policy for {clip_id}")
        if not is_safe_project_relative_path(target_value):
            continue
        unresolved = base / Path(str(target_value))
        try:
            target = unresolved.resolve(strict=True)
            if (
                not target.is_relative_to(base.resolve(strict=True))
                or unresolved.is_symlink()
                or not unresolved.is_file()
            ):
                errors.append(f"accepted clip must be a regular project file, not a symlink: {target_value}")
                continue
            metadata = probe_media(target)
        except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
            errors.append(f"cannot inspect imported clip {target_value}: {exc}")
            continue
        if expected_ratio is not None and abs(metadata["width"] / metadata["height"] - expected_ratio) > 0.02:
            errors.append(f"imported clip {target_value} does not match project.aspect_ratio")
        expected_duration = clip.get("duration_seconds")
        if (
            is_number(expected_duration)
            and is_number(tolerance)
            and abs(metadata["duration_seconds"] - float(expected_duration)) > float(tolerance)
        ):
            errors.append(f"imported clip {target_value} exceeds the allowed duration tolerance")
        for field in ("width", "height", "audio_present"):
            if item.get(field) != metadata[field]:
                errors.append(f"video ingest report {clip_id}.{field} does not match the current target")
        reported_duration = item.get("duration_seconds")
        if not is_number(reported_duration) or abs(float(reported_duration) - metadata["duration_seconds"]) > 0.05:
            errors.append(f"video ingest report {clip_id}.duration_seconds does not match the current target")
        if report_version == "1.1":
            if item.get("avg_frame_rate") != metadata["avg_frame_rate"]:
                errors.append(f"video ingest report {clip_id}.avg_frame_rate does not match the current target")
            if item.get("size_bytes") != target.stat().st_size:
                errors.append(f"video ingest report {clip_id}.size_bytes does not match the current target")
            if item.get("sha256") != sha256_file(target):
                errors.append(f"video ingest report {clip_id}.sha256 does not match the current target")
        observed_contracts.add(
            (
                metadata["width"],
                metadata["height"],
                metadata["avg_frame_rate"],
                metadata["audio_present"],
            )
        )
    if len(observed_contracts) > 1:
        errors.append("imported clips must share dimensions, frame rate, and audio-stream state")
    if report_version == "1.0":
        warnings.append(
            "legacy video ingest report 1.0 has no file hash; live media was re-probed, but re-ingest with 1.1 for exact binding"
        )


def required_style_signatures(style: dict[str, Any], schema_version: Any) -> list[str]:
    fields = ["prompt_signature"]
    if schema_version in TOPIC_STYLE_SCHEMA_VERSIONS:
        fields.extend(["core_prompt_signature", "topic_prompt_signature"])
    elif schema_version in THEME_STYLE_SCHEMA_VERSIONS:
        fields.extend(["core_prompt_signature", "theme_prompt_signature"])
    if craft_profile_active(style):
        fields.append("craft_prompt_signature")
    return [value for field in fields if isinstance((value := style.get(field)), str) and value]


def main() -> int:
    args = parse_args()
    project_path = args.project.expanduser().resolve()
    base = project_path.parent
    errors: list[str] = []
    warnings: list[str] = []

    try:
        data = load_json(project_path)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    for key in ("schema_version", "project", "creative", "style", "assets", "audio", "clips"):
        if key not in data:
            errors.append(f"missing root field: {key}")

    schema_version = data.get("schema_version")
    project = data.get("project", {})
    generation = data.get("generation")
    storyboard = data.get("storyboard")
    manual_handoff = data.get("manual_handoff")
    production_gate = data.get("production_gate")
    director = data.get("director")
    creative = data.get("creative", {})
    style = data.get("style", {})
    assets = data.get("assets", [])
    audio = data.get("audio", {})
    clips = data.get("clips", [])

    if schema_version not in ALLOWED_SCHEMA_VERSIONS:
        errors.append(f"schema_version must be one of {sorted(ALLOWED_SCHEMA_VERSIONS)}")
    if schema_version in {"1.1", "1.2", "1.3", "1.4", "1.5", "1.6"} and generation is None:
        errors.append(f"generation is required for schema_version {schema_version!r}")
    if schema_version in STORYBOARD_SCHEMA_VERSIONS and storyboard is None:
        errors.append(f"storyboard is required for schema_version {schema_version!r}")
    if schema_version in MANUAL_HANDOFF_SCHEMA_VERSIONS and manual_handoff is None:
        errors.append(f"manual_handoff is required for schema_version {schema_version!r}")
    if schema_version in MOTION_SCHEMA_VERSIONS and production_gate is None:
        errors.append(f"production_gate is required for schema_version {schema_version!r}")

    if not isinstance(project, dict):
        errors.append("project must be an object")
        project = {}
    if not isinstance(creative, dict):
        errors.append("creative must be an object")
        creative = {}
    if not isinstance(style, dict):
        errors.append("style must be an object")
        style = {}
    if not isinstance(audio, dict):
        errors.append("audio must be an object")
        audio = {}
    if generation is not None and not isinstance(generation, dict):
        errors.append("generation must be an object")
        generation = {}
    if storyboard is not None and not isinstance(storyboard, dict):
        errors.append("storyboard must be an object")
        storyboard = {}
    if manual_handoff is not None and not isinstance(manual_handoff, dict):
        errors.append("manual_handoff must be an object")
        manual_handoff = {}
    if production_gate is not None and not isinstance(production_gate, dict):
        errors.append("production_gate must be an object")
        production_gate = {}

    if schema_version in MOTION_SCHEMA_VERSIONS and isinstance(production_gate, dict):
        expected_gate_values = {
            "gate_version": "vox-production-gate-v1",
            "motion_contract_required": True,
            "storyboard_acceptance_required": True,
            "visible_cost_confirmation_required": True,
            "prompt_replay_required": True,
        }
        for key, expected in expected_gate_values.items():
            if production_gate.get(key) != expected:
                errors.append(f"production_gate.{key} must be {expected!r} for schema_version {schema_version!r}")
        for optional_flag in ("director_contract_required", "material_provenance_required"):
            if optional_flag in production_gate and not isinstance(production_gate.get(optional_flag), bool):
                errors.append(f"production_gate.{optional_flag} must be a boolean when present")
        if (
            "prompt_replay_mode" in production_gate
            and production_gate.get("prompt_replay_mode") != CANONICAL_PROMPT_REPLAY_MODE
        ):
            errors.append(
                f"production_gate.prompt_replay_mode must be {CANONICAL_PROMPT_REPLAY_MODE!r} when present"
            )

    material_provenance_active = (
        isinstance(production_gate, dict)
        and production_gate.get("material_provenance_required") is True
    )

    director_active = director_contract_active(data)
    if director_active:
        if schema_version != "1.6":
            errors.append("the director plan contract is supported only for schema_version '1.6'")
        if not isinstance(production_gate, dict) or production_gate.get("director_contract_required") is not True:
            errors.append("production_gate.director_contract_required must be true when a director plan is present")
        if not isinstance(director, dict):
            errors.append("director must be an object when the director plan contract is active")
            director = {}
        expected_director_values = {
            "contract_version": DIRECTOR_CONTRACT_VERSION,
            "coverage_policy": DIRECTOR_COVERAGE_POLICY,
            "camera_variation_policy": DIRECTOR_CAMERA_VARIATION_POLICY,
        }
        for key, expected in expected_director_values.items():
            if director.get(key) != expected:
                errors.append(f"director.{key} must be {expected!r}")
        if director.get("arc") not in DIRECTOR_ARCS:
            errors.append(f"director.arc must be one of {sorted(DIRECTOR_ARCS)}")
        if director.get("hook_type") not in HOOK_TYPES:
            errors.append(f"director.hook_type must be one of {sorted(HOOK_TYPES)}")
        if director.get("ending") not in ENDING_TYPES:
            errors.append(f"director.ending must be one of {sorted(ENDING_TYPES)}")
        selection_reason = director.get("selection_reason")
        if not isinstance(selection_reason, str) or not selection_reason.strip():
            errors.append("director.selection_reason must be a non-empty string")
        elif any(marker in selection_reason.lower() for marker in PLACEHOLDER_MARKERS):
            warnings.append("director.selection_reason still looks like a template placeholder")
        variation_exception = director.get("camera_variation_exception")
        if variation_exception is not None and (
            not isinstance(variation_exception, str) or not variation_exception.strip()
        ):
            errors.append("director.camera_variation_exception must be a non-empty string when present")

    craft_active = craft_profile_active(style)
    if (director_active or craft_active) and (
        not isinstance(production_gate, dict)
        or production_gate.get("prompt_replay_mode") != CANONICAL_PROMPT_REPLAY_MODE
    ):
        errors.append(
            f"production_gate.prompt_replay_mode must be {CANONICAL_PROMPT_REPLAY_MODE!r} "
            "when the director or papercraft contract is active"
        )
    if craft_contract_fields_present(data) and not craft_active:
        errors.append(
            "paper_mechanism/depth_plan fields require style.craft_profile_id and style.craft_prompt_signature"
        )
    if craft_active:
        if schema_version != "1.6":
            errors.append("the papercraft production profile is supported only for schema_version '1.6'")
        if not material_provenance_active:
            errors.append(
                "production_gate.material_provenance_required must be true when the papercraft profile is active"
            )
        if style.get("craft_profile_id") != CRAFT_PROFILE_ID:
            errors.append(f"style.craft_profile_id must be {CRAFT_PROFILE_ID!r}")
        if style.get("craft_prompt_signature") != CRAFT_LOCK:
            errors.append(f"style.craft_prompt_signature must be {CRAFT_LOCK!r}")

    if schema_version in MANUAL_HANDOFF_SCHEMA_VERSIONS and isinstance(manual_handoff, dict):
        required_handoff_fields = (
            "mode",
            "browser_automation",
            "storyboard_script",
            "video_generation_guide",
            "download_manifest",
            "storyboard_download_dir",
            "video_download_dir",
            "storyboard_ingest_report",
            "video_ingest_report",
            "filename_policy",
            "duration_tolerance_seconds",
        )
        for key in required_handoff_fields:
            if key not in manual_handoff:
                errors.append(f"manual_handoff.{key} is required for schema_version {schema_version!r}")
        if manual_handoff.get("mode") != "manual-guided":
            errors.append("manual_handoff.mode must be 'manual-guided'")
        if manual_handoff.get("browser_automation") != "disabled":
            errors.append("manual_handoff.browser_automation must be 'disabled'")
        if manual_handoff.get("filename_policy") != "id-with-target-extension":
            errors.append("manual_handoff.filename_policy must be 'id-with-target-extension'")

        path_fields = (
            "storyboard_script",
            "video_generation_guide",
            "download_manifest",
            "storyboard_download_dir",
            "video_download_dir",
            "storyboard_ingest_report",
            "video_ingest_report",
        )
        for key in path_fields:
            value = manual_handoff.get(key)
            if not is_safe_project_relative_path(value):
                errors.append(f"manual_handoff.{key} must be a safe project-relative path")

        tolerance = manual_handoff.get("duration_tolerance_seconds")
        if not is_number(tolerance) or not 0.25 <= float(tolerance) <= 2:
            errors.append("manual_handoff.duration_tolerance_seconds must be between 0.25 and 2")

        if args.stage in {"storyboard", "generate", "assemble"}:
            for key in ("storyboard_script", "video_generation_guide", "download_manifest"):
                value = manual_handoff.get(key)
                if is_safe_project_relative_path(value) and not resolve_path(base, value).is_file():
                    errors.append(f"manual handoff file does not exist: {value}")
            for key in ("storyboard_download_dir", "video_download_dir"):
                value = manual_handoff.get(key)
                if is_safe_project_relative_path(value) and not resolve_path(base, value).is_dir():
                    errors.append(f"manual handoff download directory does not exist: {value}")
        if args.stage in {"generate", "assemble"}:
            value = manual_handoff.get("storyboard_ingest_report")
            if is_safe_project_relative_path(value):
                report_path = resolve_path(base, value)
                if not report_path.is_file():
                    errors.append(f"storyboard ingest report does not exist: {value}")
                elif storyboard.get("provider") == "built-in-imagegen":
                    try:
                        report = json.loads(report_path.read_text(encoding="utf-8"))
                        if report.get("technical_status") != "direct-inspected":
                            errors.append("direct storyboard report must have technical_status='direct-inspected'")
                        if report.get("provider") != "built-in-imagegen" or report.get("model") != "gpt-image-2":
                            errors.append("direct storyboard report provider/model does not match the locked route")
                    except (OSError, json.JSONDecodeError) as exc:
                        errors.append(f"cannot read direct storyboard report: {exc}")
        if args.stage == "assemble":
            value = manual_handoff.get("video_ingest_report")
            if is_safe_project_relative_path(value):
                report_path = resolve_path(base, value)
                if not report_path.is_file():
                    errors.append(f"video ingest report does not exist: {value}")
                else:
                    validate_video_ingest_report(report_path, base, data, errors, warnings)

    provider = generation.get("provider") if isinstance(generation, dict) else None
    model = generation.get("model") if isinstance(generation, dict) else None
    if isinstance(generation, dict):
        if provider not in ALLOWED_PROVIDERS:
            errors.append(f"generation.provider must be one of {sorted(ALLOWED_PROVIDERS)}")
        if not isinstance(model, str) or not model.strip():
            errors.append("generation.model must be a non-empty string")

        credit_budget = generation.get("credit_budget")
        credits_spent = generation.get("credits_spent")
        credits_per_generation = generation.get("credits_per_generation")
        outputs_per_request = generation.get("outputs_per_request")
        retry_allowance = generation.get("retry_allowance")
        budget_unit = generation.get("budget_unit")

        if schema_version in STORYBOARD_SCHEMA_VERSIONS and budget_unit not in ALLOWED_BUDGET_UNITS:
            errors.append(f"generation.budget_unit must be one of {sorted(ALLOWED_BUDGET_UNITS)}")

        if not is_number(credit_budget) or float(credit_budget) <= 0:
            errors.append("generation.credit_budget must be greater than 0")
        if not is_number(credits_spent) or float(credits_spent) < 0:
            errors.append("generation.credits_spent must be at least 0")
        if not is_number(credits_per_generation) or float(credits_per_generation) < 0:
            errors.append("generation.credits_per_generation must be at least 0")
        if not isinstance(outputs_per_request, int) or isinstance(outputs_per_request, bool) or not 1 <= outputs_per_request <= 4:
            errors.append("generation.outputs_per_request must be an integer from 1 to 4")
        if not isinstance(retry_allowance, int) or isinstance(retry_allowance, bool) or retry_allowance < 0:
            errors.append("generation.retry_allowance must be a non-negative integer")
        if is_number(credit_budget) and is_number(credits_spent) and float(credits_spent) > float(credit_budget):
            errors.append("generation.credits_spent cannot exceed generation.credit_budget")

    slug = project.get("slug")
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        errors.append("project.slug must use lowercase letters, digits, and hyphens")
    if project.get("aspect_ratio") not in ALLOWED_RATIOS:
        errors.append(f"project.aspect_ratio must be one of {sorted(ALLOWED_RATIOS)}")
    if schema_version in STORYBOARD_SCHEMA_VERSIONS:
        orientation = project.get("orientation")
        if orientation not in ORIENTATION_RATIOS:
            errors.append(f"project.orientation must be one of {sorted(ORIENTATION_RATIOS)}")
        elif project.get("aspect_ratio") != ORIENTATION_RATIOS[orientation]:
            errors.append(
                f"project.aspect_ratio must be {ORIENTATION_RATIOS[orientation]!r} when orientation is {orientation!r}"
            )
        target_resolution = project.get("target_resolution")
        if not isinstance(target_resolution, dict):
            errors.append("project.target_resolution must be an object")
        else:
            width = target_resolution.get("width")
            height = target_resolution.get("height")
            if not isinstance(width, int) or isinstance(width, bool) or width < 360:
                errors.append("project.target_resolution.width must be an integer of at least 360")
            if not isinstance(height, int) or isinstance(height, bool) or height < 360:
                errors.append("project.target_resolution.height must be an integer of at least 360")
            if isinstance(width, int) and isinstance(height, int):
                expected_resolution_ratios = {"9:16": 9 / 16, "16:9": 16 / 9, "1:1": 1.0, "3:4": 3 / 4}
                expected_resolution_ratio = expected_resolution_ratios.get(project.get("aspect_ratio"))
                if expected_resolution_ratio is not None and abs(width / height - expected_resolution_ratio) > 0.02:
                    errors.append(
                        f"project.target_resolution {width}x{height} does not match aspect ratio {project.get('aspect_ratio')}"
                    )
                if orientation == "vertical" and width >= height:
                    errors.append("vertical target resolution must be taller than wide")
                elif orientation == "horizontal" and width <= height:
                    errors.append("horizontal target resolution must be wider than tall")
                elif orientation == "square" and width != height:
                    errors.append("square target resolution must use equal width and height")
                elif orientation == "portrait" and (width >= height or project.get("aspect_ratio") != "3:4"):
                    errors.append("portrait target resolution must be a 3:4 taller-than-wide frame")
    if project.get("mode") != "faceless":
        errors.append("V1 supports only project.mode='faceless'")

    target_duration = project.get("target_duration_seconds")
    if not is_number(target_duration) or not 0 < float(target_duration) <= 60:
        errors.append("project.target_duration_seconds must be greater than 0 and at most 60")

    for key in ("audience", "single_claim", "evidence", "cta", "must_say", "forbidden_claims"):
        if key not in creative:
            errors.append(f"creative.{key} is required")
    for key in ("palette", "paper", "halftone", "shadow", "motion_grammar", "narrator"):
        if key not in style:
            errors.append(f"style.{key} is required")
    if schema_version in STORYBOARD_SCHEMA_VERSIONS:
        for key in (
            "style_id",
            "prompt_signature",
            "visual_identity",
            "subject_treatment",
            "composition",
            "typography_policy",
            "negative_prompt",
            "alignment_rules",
        ):
            if key not in style:
                errors.append(f"style.{key} is required for schema_version {schema_version!r}")
        style_id = style.get("style_id")
        prompt_signature = style.get("prompt_signature")
        if not isinstance(style_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", style_id):
            errors.append("style.style_id must use lowercase letters, digits, and hyphens")
        if isinstance(style_id, str) and prompt_signature != f"STYLE_LOCK:{style_id}":
            errors.append("style.prompt_signature must equal 'STYLE_LOCK:' plus style.style_id")
        alignment_rules = style.get("alignment_rules")
        if not isinstance(alignment_rules, list) or len(alignment_rules) < 3:
            errors.append("style.alignment_rules must contain at least three rules")
    if schema_version in TOPIC_STYLE_SCHEMA_VERSIONS:
        for key in (
            "core_style_id",
            "core_prompt_signature",
            "core_invariants",
            "topic_style_id",
            "topic_prompt_signature",
            "topic_selection_mode",
            "topic_selection_reason",
            "topic_motifs",
            "topic_avoid",
        ):
            if key not in style:
                errors.append(f"style.{key} is required for schema_version {schema_version!r}")

        core_style_id = style.get("core_style_id")
        core_prompt_signature = style.get("core_prompt_signature")
        topic_style_id = style.get("topic_style_id")
        topic_prompt_signature = style.get("topic_prompt_signature")
        style_id = style.get("style_id")
        prompt_signature = style.get("prompt_signature")

        if core_style_id != "vox-editorial-core-v1":
            errors.append("style.core_style_id must remain 'vox-editorial-core-v1'")
        if core_prompt_signature != "VOX_CORE_LOCK:vox-editorial-core-v1":
            errors.append("style.core_prompt_signature must remain 'VOX_CORE_LOCK:vox-editorial-core-v1'")
        if not isinstance(topic_style_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", topic_style_id):
            errors.append("style.topic_style_id must use lowercase letters, digits, and hyphens")
        elif topic_prompt_signature != f"TOPIC_STYLE_LOCK:{topic_style_id}":
            errors.append("style.topic_prompt_signature must equal 'TOPIC_STYLE_LOCK:' plus style.topic_style_id")
        if isinstance(core_style_id, str) and isinstance(topic_style_id, str):
            expected_style_id = f"{core_style_id}--{topic_style_id}"
            if style_id != expected_style_id:
                errors.append("style.style_id must equal core_style_id + '--' + topic_style_id")
            if prompt_signature != f"STYLE_LOCK:{expected_style_id}":
                errors.append("style.prompt_signature must match the composite Vox-core and topic style id")

        for key, minimum in (("core_invariants", 6), ("topic_motifs", 2), ("topic_avoid", 1)):
            value = style.get(key)
            if not isinstance(value, list) or len(value) < minimum or not all(
                isinstance(item, str) and item.strip() for item in value
            ):
                errors.append(f"style.{key} must contain at least {minimum} non-empty strings")
        text_mode_for_invariants = storyboard.get("text_mode", ACTIVE_TEXT_MODE) if isinstance(storyboard, dict) else ACTIVE_TEXT_MODE
        expected_core_invariants = (
            LEGACY_VOX_CORE_INVARIANTS if text_mode_for_invariants == "post-deterministic" else VOX_CORE_INVARIANTS
        )
        if style.get("core_invariants") != expected_core_invariants:
            errors.append("style.core_invariants must remain the canonical vox-editorial-core-v1 rules")
        if not isinstance(style.get("topic_selection_reason"), str) or not style.get("topic_selection_reason", "").strip():
            errors.append("style.topic_selection_reason must be a non-empty string")
        if style.get("topic_selection_mode") != "auto-from-brief":
            errors.append("style.topic_selection_mode must be 'auto-from-brief'")
        if topic_style_id == "unset-topic-style":
            message = "select a topic style from references/topic-style-presets.md before storyboard generation"
            if args.stage == "plan":
                warnings.append(message)
            else:
                errors.append(message)

    if schema_version in THEME_STYLE_SCHEMA_VERSIONS:
        for key in (
            "core_style_id",
            "core_prompt_signature",
            "core_invariants",
            "theme_registry_version",
            "theme_id",
            "theme_prompt_signature",
            "narration_profile_id",
            "narration_prompt_signature",
            "theme_selection_mode",
            "theme_selection_reason",
            "topic_motifs",
            "topic_avoid",
        ):
            if key not in style:
                errors.append(f"style.{key} is required for schema_version {schema_version!r}")

        core_style_id = style.get("core_style_id")
        core_prompt_signature = style.get("core_prompt_signature")
        theme_id = style.get("theme_id")
        theme_prompt_signature = style.get("theme_prompt_signature")
        narration_profile_id = style.get("narration_profile_id")
        narration_prompt_signature = style.get("narration_prompt_signature")
        style_id = style.get("style_id")
        prompt_signature = style.get("prompt_signature")
        if core_style_id != "vox-editorial-core-v1":
            errors.append("style.core_style_id must remain 'vox-editorial-core-v1'")
        if core_prompt_signature != "VOX_CORE_LOCK:vox-editorial-core-v1":
            errors.append("style.core_prompt_signature must remain 'VOX_CORE_LOCK:vox-editorial-core-v1'")
        if not isinstance(theme_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", theme_id):
            errors.append("style.theme_id must use lowercase letters, digits, and hyphens")
        elif theme_prompt_signature != f"THEME_LOCK:{theme_id}":
            errors.append("style.theme_prompt_signature must equal 'THEME_LOCK:' plus style.theme_id")
        if isinstance(theme_id, str):
            expected_narration_id = f"{theme_id}-narration-v1"
            if narration_profile_id != expected_narration_id:
                errors.append("style.narration_profile_id must equal theme_id + '-narration-v1'")
            if narration_prompt_signature != f"NARRATION_LOCK:{expected_narration_id}":
                errors.append("style.narration_prompt_signature must match style.narration_profile_id")
        if isinstance(core_style_id, str) and isinstance(theme_id, str):
            expected_style_id = f"{core_style_id}--{theme_id}"
            if style_id != expected_style_id:
                errors.append("schema 1.6 style.style_id must equal core_style_id + '--' + theme_id")
            if prompt_signature != f"STYLE_LOCK:{expected_style_id}":
                errors.append("schema 1.6 style.prompt_signature must match the Vox-core and theme composite id")

        for key, minimum in (("core_invariants", 6), ("topic_motifs", 2), ("topic_avoid", 1)):
            value = style.get(key)
            if not isinstance(value, list) or len(value) < minimum or not all(
                isinstance(item, str) and item.strip() for item in value
            ):
                errors.append(f"style.{key} must contain at least {minimum} non-empty strings")
        text_mode_for_invariants = storyboard.get("text_mode", ACTIVE_TEXT_MODE) if isinstance(storyboard, dict) else ACTIVE_TEXT_MODE
        expected_core_invariants = (
            LEGACY_VOX_CORE_INVARIANTS if text_mode_for_invariants == "post-deterministic" else VOX_CORE_INVARIANTS
        )
        if style.get("core_invariants") != expected_core_invariants:
            errors.append("style.core_invariants must remain the canonical vox-editorial-core-v1 rules")
        if style.get("theme_selection_mode") not in {"auto-from-brief", "user-selected", "series-locked"}:
            errors.append("style.theme_selection_mode must be auto-from-brief, user-selected, or series-locked")
        if not isinstance(style.get("theme_selection_reason"), str) or not style.get("theme_selection_reason", "").strip():
            errors.append("style.theme_selection_reason must be a non-empty string")

        ratio = project.get("aspect_ratio")
        if isinstance(ratio, str):
            errors.extend(verify_embedded_theme(style, "full-explainer", ratio))
            try:
                resolved_record = resolve_theme(str(theme_id), "full-explainer", ratio)
                resolved_theme = resolved_record["style"]
                expected_fields = {
                    "visual_identity": f"{resolved_theme['idiom']} inside an original claim-first editorial information system",
                    "palette": resolved_theme["palette"],
                    "paper": "; ".join(resolved_theme["materials"]),
                    "halftone": resolved_theme["finish"],
                    "composition": resolved_theme["composition"],
                    "typography_policy": resolved_theme["typography_policy"],
                    "motion_grammar": resolved_theme["motion_grammar"],
                    "negative_prompt": resolved_theme["negative_prompt"],
                    "narration_profile_id": resolved_record["narration_profile"]["id"],
                    "narration_prompt_signature": resolved_record["narration_profile"]["prompt_signature"],
                    "narrator": render_narrator_contract(resolved_record),
                }
                if style.get("theme_distinctiveness_contract_version") is not None:
                    expected_fields["theme_distinctiveness"] = resolved_theme["distinctiveness"]
                for field, expected in expected_fields.items():
                    if style.get(field) != expected:
                        errors.append(f"style.{field} must resolve exactly from registered theme {theme_id!r}")
            except ValueError as exc:
                errors.append(str(exc))

    for label, value in (
        ("project.title", project.get("title")),
        ("creative.audience", creative.get("audience")),
        ("creative.single_claim", creative.get("single_claim")),
        ("creative.cta", creative.get("cta")),
    ):
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{label} must be a non-empty string")
        elif any(marker in value.lower() for marker in PLACEHOLDER_MARKERS):
            warnings.append(f"{label} still looks like a template placeholder")

    if not isinstance(assets, list):
        errors.append("assets must be an array")
        assets = []
    asset_ids: set[str] = set()
    for index, asset in enumerate(assets):
        prefix = f"assets[{index}]"
        if not isinstance(asset, dict):
            errors.append(f"{prefix} must be an object")
            continue
        asset_id = asset.get("id")
        if not isinstance(asset_id, str) or not asset_id:
            errors.append(f"{prefix}.id must be a non-empty string")
        elif asset_id in asset_ids:
            errors.append(f"duplicate asset id: {asset_id}")
        else:
            asset_ids.add(asset_id)
        path_value = asset.get("path")
        if not isinstance(path_value, str) or not path_value:
            errors.append(f"{prefix}.path must be a non-empty string")
        elif args.stage in {"storyboard", "generate", "assemble"} and not resolve_path(base, path_value).is_file():
            errors.append(f"asset file does not exist: {path_value}")
        if args.stage in {"storyboard", "generate", "assemble"} and asset.get("rights_confirmed") is not True:
            errors.append(f"{prefix}.rights_confirmed must be true before image or video generation")

    if isinstance(storyboard, dict):
        storyboard_provider = storyboard.get("provider")
        if storyboard_provider not in ALLOWED_STORYBOARD_PROVIDERS:
            errors.append(f"storyboard.provider must be one of {sorted(ALLOWED_STORYBOARD_PROVIDERS)}")
        storyboard_model = storyboard.get("model")
        if storyboard_provider == "built-in-imagegen":
            if storyboard_model != "gpt-image-2":
                errors.append("storyboard.model must be 'gpt-image-2' for built-in-imagegen")
        elif storyboard_model != "image-2":
            errors.append("storyboard.model must be 'image-2' for legacy Gemini or Google Flow storyboards")
        storyboard_generation_mode = storyboard.get("generation_mode")
        if storyboard_generation_mode not in ALLOWED_STORYBOARD_GENERATION_MODES:
            errors.append(
                f"storyboard.generation_mode must be one of {sorted(ALLOWED_STORYBOARD_GENERATION_MODES)}"
            )
        if storyboard.get("aspect_ratio_strategy") != "match-project":
            errors.append("storyboard.aspect_ratio_strategy must be 'match-project'")
        if storyboard.get("style_source") != "project.style":
            errors.append("storyboard.style_source must be 'project.style'")
        if storyboard.get("video_reference_policy") != "attach-accepted-storyboards":
            errors.append("storyboard.video_reference_policy must be 'attach-accepted-storyboards'")
        text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
        text_language = storyboard.get("text_language", "auto")
        resolved_text_language = resolve_text_language(data)
        reference_pack_mode = storyboard.get("reference_pack_mode", "anchor-plus-beats")
        if text_mode not in ALLOWED_TEXT_MODES:
            errors.append(f"storyboard.text_mode must be one of {sorted(ALLOWED_TEXT_MODES)}")
        if text_language not in ALLOWED_TEXT_LANGUAGES:
            errors.append(f"storyboard.text_language must be one of {sorted(ALLOWED_TEXT_LANGUAGES)}")
        if text_mode in {ACTIVE_TEXT_MODE, "integrated-exact"} and resolved_text_language not in EXPLICIT_TEXT_LANGUAGES:
            errors.append("storyboard.text_language could not be resolved to Chinese, English, or bilingual")
        if reference_pack_mode not in ALLOWED_REFERENCE_PACK_MODES:
            errors.append(
                f"storyboard.reference_pack_mode must be one of {sorted(ALLOWED_REFERENCE_PACK_MODES)}"
            )
        if storyboard_generation_mode == "first-last-per-clip" and reference_pack_mode != "first-last":
            errors.append("first-last-per-clip generation requires storyboard.reference_pack_mode 'first-last'")
        if reference_pack_mode == "first-last" and storyboard_generation_mode != "first-last-per-clip":
            errors.append("storyboard.reference_pack_mode 'first-last' requires first-last-per-clip generation")
        if reference_pack_mode == "three-frame-integrated" and text_mode not in {ACTIVE_TEXT_MODE, "integrated-exact"}:
            errors.append("three-frame-integrated reference packs require an integrated storyboard text mode")
        storyboard_budget_unit = storyboard.get("budget_unit")
        if schema_version in STORYBOARD_SCHEMA_VERSIONS and storyboard_budget_unit not in ALLOWED_BUDGET_UNITS:
            errors.append(f"storyboard.budget_unit must be one of {sorted(ALLOWED_BUDGET_UNITS)}")
        storyboard_credit_budget = storyboard.get("credit_budget")
        storyboard_credits_spent = storyboard.get("credits_spent")
        storyboard_cost = storyboard.get("credits_per_generation")
        storyboard_outputs = storyboard.get("outputs_per_prompt")
        storyboard_retries = storyboard.get("retry_allowance")
        if not is_number(storyboard_credit_budget) or float(storyboard_credit_budget) < 0:
            errors.append("storyboard.credit_budget must be at least 0")
        if not is_number(storyboard_credits_spent) or float(storyboard_credits_spent) < 0:
            errors.append("storyboard.credits_spent must be at least 0")
        if not is_number(storyboard_cost) or float(storyboard_cost) < 0:
            errors.append("storyboard.credits_per_generation must be at least 0")
        if storyboard_outputs != 1:
            errors.append("storyboard.outputs_per_prompt must be 1")
        if not isinstance(storyboard_retries, int) or isinstance(storyboard_retries, bool) or storyboard_retries < 0:
            errors.append("storyboard.retry_allowance must be a non-negative integer")
        if (
            is_number(storyboard_credit_budget)
            and is_number(storyboard_credits_spent)
            and float(storyboard_credits_spent) > float(storyboard_credit_budget)
        ):
            errors.append("storyboard.credits_spent cannot exceed storyboard.credit_budget")

        style_anchor = storyboard.get("style_anchor_image")
        if not isinstance(style_anchor, str) or not style_anchor:
            errors.append("storyboard.style_anchor_image must be a non-empty path")
        elif args.stage in {"generate", "assemble"} and not resolve_path(base, style_anchor).is_file():
            errors.append(f"accepted storyboard style anchor does not exist: {style_anchor}")

        contact_sheet = storyboard.get("reference_contact_sheet")
        if contact_sheet not in (None, "") and not isinstance(contact_sheet, str):
            errors.append("storyboard.reference_contact_sheet must be a string")
        elif (
            isinstance(contact_sheet, str)
            and contact_sheet
            and args.stage in {"storyboard", "generate", "assemble"}
            and not resolve_path(base, contact_sheet).is_file()
        ):
            errors.append(f"storyboard reference contact sheet does not exist: {contact_sheet}")

    if not isinstance(clips, list) or not clips:
        errors.append("clips must be a non-empty array")
        clips = []
    elif len(clips) > 6:
        errors.append("V1 supports at most 6 clips")

    clip_ids: set[str] = set()
    storyboard_ids: set[str] = set()
    storyboard_frame_count = 0
    total_duration = 0.0
    camera_policies: list[str] = []
    for index, clip in enumerate(clips):
        prefix = f"clips[{index}]"
        if not isinstance(clip, dict):
            errors.append(f"{prefix} must be an object")
            continue

        clip_id = clip.get("id")
        if not isinstance(clip_id, str) or not clip_id:
            errors.append(f"{prefix}.id must be a non-empty string")
        elif clip_id in clip_ids:
            errors.append(f"duplicate clip id: {clip_id}")
        else:
            clip_ids.add(clip_id)

        duration = clip.get("duration_seconds")
        if not is_number(duration) or not 3 <= float(duration) <= 10:
            errors.append(f"{prefix}.duration_seconds must be between 3 and 10")
            continue
        duration = float(duration)
        total_duration += duration
        if provider == "google-flow" and model == "gemini-omni-flash" and duration not in OMNI_FLASH_DURATIONS:
            errors.append(
                f"{prefix}.duration_seconds must be one of {sorted(OMNI_FLASH_DURATIONS)} for Google Flow Omni Flash"
            )
        elif provider != "google-flow" and duration > 9:
            warnings.append(f"{prefix} uses more than the recommended 9-second safety duration")

        voiceover = clip.get("voiceover")
        if not isinstance(voiceover, str) or not voiceover.strip():
            errors.append(f"{prefix}.voiceover must be non-empty")
        elif "replace with" in voiceover.lower():
            warnings.append(f"{prefix}.voiceover still looks like a template placeholder")

        motion_contract = clip.get("motion_contract")
        if schema_version in MOTION_SCHEMA_VERSIONS:
            if not isinstance(motion_contract, dict):
                errors.append(f"{prefix}.motion_contract is required for schema_version {schema_version!r}")
                motion_contract = {}
            for field in ("opening_state", "closing_state"):
                value = motion_contract.get(field)
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{prefix}.motion_contract.{field} must be a non-empty string")
            camera_policy = motion_contract.get("camera_policy")
            if camera_policy not in ALLOWED_CAMERA_POLICIES:
                errors.append(
                    f"{prefix}.motion_contract.camera_policy must be one of {sorted(ALLOWED_CAMERA_POLICIES)}"
                )
            else:
                camera_policies.append(camera_policy)
            transition_out = motion_contract.get("transition_out")
            if transition_out not in ALLOWED_TRANSITIONS:
                errors.append(
                    f"{prefix}.motion_contract.transition_out must be one of {sorted(ALLOWED_TRANSITIONS)}"
                )
            closing_hold = motion_contract.get("closing_hold_seconds")
            if not is_number(closing_hold) or not 0.5 <= float(closing_hold) <= min(3.0, duration * 0.4):
                errors.append(
                    f"{prefix}.motion_contract.closing_hold_seconds must be between 0.5 and {min(3.0, duration * 0.4):g}"
                )
            simultaneous = motion_contract.get("max_simultaneous_actions")
            if not isinstance(simultaneous, int) or isinstance(simultaneous, bool) or not 1 <= simultaneous <= 2:
                errors.append(f"{prefix}.motion_contract.max_simultaneous_actions must be 1 or 2")
            forbidden_motion = motion_contract.get("forbidden_motion")
            if not isinstance(forbidden_motion, list) or len(forbidden_motion) < 3 or not all(
                isinstance(value, str) and value.strip() for value in forbidden_motion
            ):
                errors.append(f"{prefix}.motion_contract.forbidden_motion must contain at least three rules")

        if craft_active:
            if motion_contract.get("max_simultaneous_actions") != 1:
                errors.append(
                    f"{prefix}.motion_contract.max_simultaneous_actions must be 1 when "
                    f"{CRAFT_PROFILE_ID!r} is active"
                )
            paper_mechanism = clip.get("paper_mechanism")
            if not isinstance(paper_mechanism, dict):
                errors.append(f"{prefix}.paper_mechanism is required when {CRAFT_PROFILE_ID!r} is active")
                paper_mechanism = {}
            if paper_mechanism.get("type") not in CRAFT_MECHANISMS:
                errors.append(f"{prefix}.paper_mechanism.type must be one of {sorted(CRAFT_MECHANISMS)}")
            target_layer = paper_mechanism.get("target_layer")
            if not isinstance(target_layer, str) or not target_layer.strip():
                errors.append(f"{prefix}.paper_mechanism.target_layer must be a non-empty string")
            for field, expected in PAPER_MECHANISM_POLICY_VALUES.items():
                if paper_mechanism.get(field) != expected:
                    errors.append(
                        f"{prefix}.paper_mechanism.{field} must equal {expected!r}"
                    )

        beats = clip.get("beats")
        clip_framings: set[str] = set()
        if not isinstance(beats, list) or not beats:
            errors.append(f"{prefix}.beats must be a non-empty array")
        else:
            cursor = 0.0
            for beat_index, beat in enumerate(beats):
                beat_prefix = f"{prefix}.beats[{beat_index}]"
                if not isinstance(beat, dict):
                    errors.append(f"{beat_prefix} must be an object")
                    continue
                start = beat.get("start")
                end = beat.get("end")
                if not is_number(start) or not is_number(end):
                    errors.append(f"{beat_prefix} start and end must be numbers")
                    continue
                start = float(start)
                end = float(end)
                if abs(start - cursor) > 0.05:
                    errors.append(f"{beat_prefix} begins at {start}, expected {cursor:.2f}")
                if end <= start:
                    errors.append(f"{beat_prefix}.end must be after start")
                if not isinstance(beat.get("anchor"), str) or not beat.get("anchor", "").strip():
                    errors.append(f"{beat_prefix}.anchor must be non-empty")
                if not isinstance(beat.get("visual"), str) or not beat.get("visual", "").strip():
                    errors.append(f"{beat_prefix}.visual must be non-empty")
                if director_active:
                    framing = beat.get("framing")
                    if framing not in FRAMING_TYPES:
                        errors.append(f"{beat_prefix}.framing must be one of {sorted(FRAMING_TYPES)}")
                    else:
                        clip_framings.add(framing)
                if craft_active:
                    depth_plan = beat.get("depth_plan")
                    if not isinstance(depth_plan, dict):
                        errors.append(
                            f"{beat_prefix}.depth_plan is required when {CRAFT_PROFILE_ID!r} is active"
                        )
                        depth_plan = {}
                    for field in DEPTH_PLAN_FIELDS:
                        value = depth_plan.get(field)
                        if not isinstance(value, str) or not value.strip():
                            errors.append(f"{beat_prefix}.depth_plan.{field} must be a non-empty string")
                if schema_version in MOTION_SCHEMA_VERSIONS:
                    motion = beat.get("motion")
                    if not isinstance(motion, dict):
                        errors.append(f"{beat_prefix}.motion is required for schema_version {schema_version!r}")
                    else:
                        for field in ("layer_group", "entry", "action", "settle"):
                            value = motion.get(field)
                            if not isinstance(value, str) or not value.strip():
                                errors.append(f"{beat_prefix}.motion.{field} must be a non-empty string")
                        if motion.get("energy") not in {"low", "medium", "high", "key-reveal"}:
                            errors.append(
                                f"{beat_prefix}.motion.energy must be low, medium, high, or key-reveal"
                            )
                if isinstance(storyboard, dict) and storyboard.get("text_mode", ACTIVE_TEXT_MODE) in {
                    ACTIVE_TEXT_MODE,
                    "integrated-exact",
                }:
                    current_text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
                    has_text = beat_has_text(beat)
                    if current_text_mode == "integrated-exact" or has_text:
                        onscreen_text = beat.get("onscreen_text")
                        text_error = validate_onscreen_text(onscreen_text, resolve_text_language(data))
                        if text_error:
                            errors.append(f"{beat_prefix}.onscreen_text {text_error}")
                        text_layout = beat.get("text_layout")
                        if not isinstance(text_layout, str) or not text_layout.strip():
                            errors.append(f"{beat_prefix}.text_layout must be non-empty when onscreen_text is present")
                    elif "text_layout" in beat:
                        errors.append(f"{beat_prefix}.text_layout must be omitted when the beat has no onscreen_text")
                cursor = end
            if abs(cursor - duration) > 0.05:
                errors.append(f"{prefix}.beats end at {cursor:.2f}, expected clip duration {duration:.2f}")
            if schema_version in MOTION_SCHEMA_VERSIONS and isinstance(motion_contract, dict):
                closing_hold = motion_contract.get("closing_hold_seconds")
                last_beat = beats[-1] if beats else None
                if (
                    is_number(closing_hold)
                    and isinstance(last_beat, dict)
                    and is_number(last_beat.get("start"))
                    and duration - float(last_beat["start"]) < float(closing_hold) + 0.5
                ):
                    errors.append(
                        f"{prefix} final beat must leave at least 0.5 seconds of action before the closing hold"
                    )
        if director_active:
            coverage_exception = clip.get("coverage_exception")
            if coverage_exception is not None and (
                not isinstance(coverage_exception, str) or not coverage_exception.strip()
            ):
                errors.append(f"{prefix}.coverage_exception must be a non-empty string when present")
            if len(clip_framings) < 2 and not (
                isinstance(coverage_exception, str) and coverage_exception.strip()
            ):
                errors.append(
                    f"{prefix} must use at least two framing types or record a coverage_exception"
                )

        storyboard_frames = clip.get("storyboard_frames")
        if schema_version in STORYBOARD_SCHEMA_VERSIONS:
            if not isinstance(storyboard_frames, list) or not storyboard_frames:
                errors.append(f"{prefix}.storyboard_frames must contain the required storyboard frames")
                storyboard_frames = []
            reference_pack_mode = storyboard.get("reference_pack_mode") if isinstance(storyboard, dict) else None
            generation_mode = storyboard.get("generation_mode") if isinstance(storyboard, dict) else None
            expected_beat_indices: list[int] = []
            if generation_mode == "first-last-per-clip" or reference_pack_mode == "first-last":
                if not isinstance(beats, list) or len(beats) < 2:
                    errors.append(f"{prefix} first-last mode requires at least two beats")
                else:
                    expected_beat_indices = [0, len(beats) - 1]
                    if len(storyboard_frames) != 2:
                        errors.append(
                            f"{prefix}.storyboard_frames has {len(storyboard_frames)} frames, expected exactly 2 opening/closing frames"
                        )
                    for middle_index, middle_beat in enumerate(beats[1:-1], start=1):
                        if isinstance(middle_beat, dict) and beat_has_text(middle_beat):
                            errors.append(
                                f"{prefix}.beats[{middle_index}] cannot contain onscreen_text in first-last mode; "
                                "move exact image typography to the opening/closing beat or deterministic post"
                            )
            elif isinstance(beats, list):
                expected_beat_indices = list(range(len(beats)))
                if len(storyboard_frames) != len(beats):
                    errors.append(
                        f"{prefix}.storyboard_frames has {len(storyboard_frames)} frames, expected {len(beats)} for one-image-per-beat"
                    )
            if reference_pack_mode in {
                "three-frame",
                "three-frame-integrated",
            }:
                if not isinstance(beats, list) or len(beats) != 3 or len(storyboard_frames) != 3:
                    errors.append(f"{prefix} must contain exactly three beats and three storyboard frames")

            for frame_index, frame in enumerate(storyboard_frames):
                frame_prefix = f"{prefix}.storyboard_frames[{frame_index}]"
                storyboard_frame_count += 1
                if not isinstance(frame, dict):
                    errors.append(f"{frame_prefix} must be an object")
                    continue
                frame_id = frame.get("id")
                if not isinstance(frame_id, str) or not frame_id:
                    errors.append(f"{frame_prefix}.id must be a non-empty string")
                elif frame_id in storyboard_ids:
                    errors.append(f"duplicate storyboard frame id: {frame_id}")
                else:
                    storyboard_ids.add(frame_id)
                expected_beat_index = (
                    expected_beat_indices[frame_index]
                    if frame_index < len(expected_beat_indices)
                    else frame_index
                )
                if frame.get("beat_index") != expected_beat_index:
                    errors.append(f"{frame_prefix}.beat_index must equal {expected_beat_index}")

                frame_status = frame.get("status")
                if frame_status not in STORYBOARD_STATUSES:
                    errors.append(f"{frame_prefix}.status must be one of {sorted(STORYBOARD_STATUSES)}")
                if args.stage == "storyboard" and frame_status == "planned":
                    errors.append(f"{frame_prefix}.status must be approved before storyboard generation")
                if args.stage in {"generate", "assemble"} and frame_status != "accepted":
                    errors.append(f"{frame_prefix}.status must be accepted before video generation")

                frame_prompt = frame.get("prompt_file")
                frame_image = frame.get("image_file")
                if not isinstance(frame_prompt, str) or not frame_prompt:
                    errors.append(f"{frame_prefix}.prompt_file must be a non-empty path")
                elif schema_version in MANUAL_HANDOFF_SCHEMA_VERSIONS and not is_safe_project_relative_path(frame_prompt):
                    errors.append(f"{frame_prefix}.prompt_file must be a safe project-relative path")
                elif args.stage in {"storyboard", "generate", "assemble"}:
                    prompt_path = resolve_path(base, frame_prompt)
                    if not prompt_path.is_file():
                        errors.append(f"storyboard prompt file does not exist: {frame_prompt}")
                    elif schema_version in STORYBOARD_SCHEMA_VERSIONS:
                        prompt_text = prompt_path.read_text(encoding="utf-8")
                        for signature in required_style_signatures(style, schema_version):
                            if signature not in prompt_text:
                                errors.append(f"storyboard prompt is missing style signature {signature!r}: {frame_prompt}")
                        frame_beat_index = frame.get("beat_index")
                        beat_for_frame = (
                            beats[frame_beat_index]
                            if isinstance(beats, list)
                            and isinstance(frame_beat_index, int)
                            and 0 <= frame_beat_index < len(beats)
                            else {}
                        )
                        if (
                            isinstance(production_gate, dict)
                            and production_gate.get("prompt_replay_mode")
                            == CANONICAL_PROMPT_REPLAY_MODE
                            and isinstance(beat_for_frame, dict)
                            and isinstance(storyboard, dict)
                        ):
                            try:
                                canonical_storyboard_prompt = render_storyboard_prompt(
                                    data,
                                    style,
                                    storyboard,
                                    clip,
                                    beat_for_frame,
                                    int(frame_beat_index),
                                )
                            except (KeyError, TypeError, ValueError) as exc:
                                errors.append(
                                    f"cannot render canonical storyboard prompt {frame_prompt}: {exc}"
                                )
                            else:
                                if prompt_text != canonical_storyboard_prompt:
                                    errors.append(
                                        f"storyboard prompt differs from the canonical exact scaffold; "
                                        f"update the manifest and regenerate it: {frame_prompt}"
                                    )
                        if director_active:
                            if DIRECTOR_LOCK not in prompt_text:
                                errors.append(f"storyboard prompt is missing {DIRECTOR_LOCK}: {frame_prompt}")
                            if isinstance(director, dict) and isinstance(beat_for_frame, dict):
                                missing = missing_exact_lines(
                                    prompt_text,
                                    director_storyboard_lines(director, clip, beat_for_frame),
                                )
                                if missing:
                                    errors.append(
                                        f"storyboard prompt has stale or missing director contract lines "
                                        f"({len(missing)}): {frame_prompt}"
                                    )
                        if isinstance(beat_for_frame, dict):
                            start = beat_for_frame.get("start")
                            end = beat_for_frame.get("end")
                            anchor = beat_for_frame.get("anchor")
                            visual = beat_for_frame.get("visual")
                            if is_number(start) and is_number(end):
                                try:
                                    beat_lines = [
                                        f"Beat: {float(start):.2f}-{float(end):.2f}s, narration anchor: “{canonical_prompt_text(anchor)}”",
                                        f"Frozen visual moment: {canonical_prompt_text(visual)}",
                                    ]
                                except ValueError:
                                    beat_lines = []
                                if missing_exact_lines(prompt_text, beat_lines):
                                    errors.append(
                                        f"storyboard prompt has stale beat timing, anchor, or visual: {frame_prompt}"
                                    )
                        if craft_active:
                            if CRAFT_LOCK not in prompt_text:
                                errors.append(f"storyboard prompt is missing {CRAFT_LOCK}: {frame_prompt}")
                            depth_plan = beat_for_frame.get("depth_plan") if isinstance(beat_for_frame, dict) else None
                            if isinstance(depth_plan, dict):
                                for field in DEPTH_PLAN_FIELDS:
                                    value = depth_plan.get(field)
                                    if isinstance(value, str) and value not in prompt_text:
                                        errors.append(
                                            f"storyboard prompt is missing depth-plan fragment {field!r}: {frame_prompt}"
                                        )
                            if isinstance(paper_mechanism, dict):
                                for field in ("type", *PAPER_MECHANISM_FIELDS):
                                    value = paper_mechanism.get(field)
                                    if isinstance(value, str) and value not in prompt_text:
                                        errors.append(
                                            f"storyboard prompt is missing paper-mechanism fragment {field!r}: {frame_prompt}"
                                        )
                            if isinstance(paper_mechanism, dict) and isinstance(depth_plan, dict):
                                missing = missing_exact_lines(
                                    prompt_text,
                                    craft_storyboard_lines(paper_mechanism, depth_plan),
                                )
                                if missing:
                                    errors.append(
                                        f"storyboard prompt has stale or missing papercraft contract lines "
                                        f"({len(missing)}): {frame_prompt}"
                                    )
                        if material_provenance_active:
                            missing = missing_exact_lines(
                                prompt_text, material_storyboard_lines(style)
                            )
                            if missing:
                                errors.append(
                                    f"storyboard prompt has stale or missing material-provenance lines "
                                    f"({len(missing)}): {frame_prompt}"
                                )
                        if isinstance(beat_for_frame, dict):
                            try:
                                replay_lines = storyboard_replay_contract_lines(
                                    data, clip, beat_for_frame
                                )
                                replay_prompt = prompt_text
                                if beat_has_text(beat_for_frame):
                                    replay_prompt = mask_storyboard_exact_text_for_contract_scan(
                                        prompt_text,
                                        beat_for_frame.get("onscreen_text"),
                                        resolve_text_language(data),
                                    )
                                conflicts = conflicting_contract_lines(
                                    replay_prompt, replay_lines
                                )
                            except (KeyError, TypeError, ValueError):
                                conflicts = []
                            if conflicts:
                                errors.append(
                                    f"storyboard prompt contains conflicting or duplicate contract lines "
                                    f"({len(conflicts)}): {frame_prompt}"
                                )
                        text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
                        if text_mode in {ACTIVE_TEXT_MODE, "integrated-exact"}:
                            resolved_text_language = resolve_text_language(data)
                            language_lock = f"TEXT_LANGUAGE_RESOLVED:{resolved_text_language}"
                            if language_lock not in prompt_text:
                                errors.append(f"storyboard prompt is missing {language_lock}: {frame_prompt}")
                            if DECLARED_TEXT_PRECEDENCE_LOCK not in prompt_text:
                                errors.append(
                                    f"storyboard prompt is missing {DECLARED_TEXT_PRECEDENCE_LOCK}: {frame_prompt}"
                                )
                            text_lock = (
                                f"TEXT_FIDELITY_LOCK:{resolved_text_language}"
                                if beat_has_text(beat_for_frame)
                                else "TEXT_POLICY_LOCK:visual-only-beat"
                            )
                            if text_lock not in prompt_text:
                                errors.append(f"storyboard prompt is missing {text_lock}: {frame_prompt}")
                            if (
                                isinstance(beat_for_frame, dict)
                                and (text_mode == "integrated-exact" or beat_has_text(beat_for_frame))
                            ):
                                text_issues = exact_text_block_violations(
                                    prompt_text,
                                    beat_for_frame.get("onscreen_text"),
                                    resolved_text_language,
                                    beat_for_frame.get(
                                        "text_layout",
                                        "one large editorial headline card inside the safe area",
                                    ),
                                )
                                if text_issues:
                                    errors.append(
                                        f"storyboard prompt has stale or missing exact text/layout: {frame_prompt}"
                                    )
                if not isinstance(frame_image, str) or not frame_image:
                    errors.append(f"{frame_prefix}.image_file must be a non-empty path")
                elif schema_version in MANUAL_HANDOFF_SCHEMA_VERSIONS and not is_safe_project_relative_path(frame_image):
                    errors.append(f"{frame_prefix}.image_file must be a safe project-relative path")
                elif args.stage in {"generate", "assemble"}:
                    frame_image_path = resolve_path(base, frame_image)
                    if not frame_image_path.is_file():
                        errors.append(f"accepted storyboard image does not exist: {frame_image}")
                    else:
                        try:
                            image_width, image_height = probe_dimensions(frame_image_path)
                            expected_ratio = EXPECTED_RATIOS.get(project.get("aspect_ratio"))
                            if expected_ratio is not None and abs(image_width / image_height - expected_ratio) > 0.02:
                                errors.append(
                                    f"storyboard image {frame_image} is {image_width}x{image_height}, not project ratio {project.get('aspect_ratio')}"
                                )
                        except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
                            errors.append(f"cannot inspect storyboard image {frame_image}: {exc}")

        references = clip.get("references")
        if not isinstance(references, list):
            errors.append(f"{prefix}.references must be an array")
        else:
            for asset_id in references:
                if asset_id not in asset_ids:
                    errors.append(f"{prefix} references unknown asset id: {asset_id}")

        status = clip.get("status")
        if status not in ALLOWED_STATUSES:
            errors.append(f"{prefix}.status must be one of {sorted(ALLOWED_STATUSES)}")
        if args.stage == "generate" and status == "planned":
            errors.append(f"{prefix}.status must be approved before generation")
        if schema_version in MANUAL_HANDOFF_SCHEMA_VERSIONS and args.stage == "assemble" and status != "accepted":
            errors.append(f"{prefix}.status must be accepted before manual-guided assembly")

        for field in ("prompt_file", "output_file"):
            value = clip.get(field)
            if not isinstance(value, str) or not value:
                errors.append(f"{prefix}.{field} must be a non-empty path")
            elif schema_version in MANUAL_HANDOFF_SCHEMA_VERSIONS and not is_safe_project_relative_path(value):
                errors.append(f"{prefix}.{field} must be a safe project-relative path")

        prompt_file = clip.get("prompt_file")
        if args.stage in {"generate", "assemble"} and isinstance(prompt_file, str) and prompt_file:
            resolved_prompt = resolve_path(base, prompt_file)
            if not resolved_prompt.is_file():
                errors.append(f"prompt file does not exist: {prompt_file}")
            elif schema_version in STORYBOARD_SCHEMA_VERSIONS:
                prompt_text = resolved_prompt.read_text(encoding="utf-8")
                if (
                    isinstance(production_gate, dict)
                    and production_gate.get("prompt_replay_mode")
                    == CANONICAL_PROMPT_REPLAY_MODE
                ):
                    try:
                        canonical_video_prompt = render_video_prompt(data, clip, index)
                    except (KeyError, TypeError, ValueError) as exc:
                        errors.append(
                            f"cannot render canonical video prompt {prompt_file}: {exc}"
                        )
                    else:
                        if prompt_text != canonical_video_prompt:
                            errors.append(
                                f"video prompt differs from the canonical exact scaffold; "
                                f"update the manifest and regenerate it: {prompt_file}"
                            )
                for signature in required_style_signatures(style, schema_version):
                    if signature not in prompt_text:
                        errors.append(f"video prompt is missing style signature {signature!r}: {prompt_file}")
                if schema_version in MOTION_SCHEMA_VERSIONS:
                    for token in (
                        "MOTION_CONTRACT_LOCK:vox-paper-motion-v1",
                        "Camera policy:",
                        "Opening state:",
                        "Closing state:",
                        "Forbidden motion:",
                    ):
                        if token not in prompt_text:
                            errors.append(f"schema {schema_version} video prompt is missing {token!r}: {prompt_file}")
                    if isinstance(motion_contract, dict):
                        missing = missing_exact_lines(
                            prompt_text, motion_video_lines(motion_contract)
                        )
                        if missing:
                            errors.append(
                                f"video prompt has stale or missing motion-contract lines "
                                f"({len(missing)}): {prompt_file}"
                            )
                    if isinstance(beats, list):
                        for beat_index, beat in enumerate(beats):
                            if not isinstance(beat, dict):
                                continue
                            try:
                                expected_beat_lines = video_beat_lines(
                                    beat,
                                    director_active=director_active,
                                    craft_active=craft_active,
                                )
                            except (KeyError, TypeError, ValueError):
                                continue
                            missing = missing_exact_lines(prompt_text, expected_beat_lines)
                            if missing:
                                errors.append(
                                    f"video prompt has stale or missing beat {beat_index + 1} lines "
                                    f"({len(missing)}): {prompt_file}"
                                )
                text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
                if text_mode in {ACTIVE_TEXT_MODE, "integrated-exact"}:
                    if DECLARED_TEXT_PRECEDENCE_LOCK not in prompt_text:
                        errors.append(
                            f"video prompt is missing {DECLARED_TEXT_PRECEDENCE_LOCK}: {prompt_file}"
                        )
                    text_lock = (
                        f"TEXT_PRESERVATION_LOCK:{resolve_text_language(data)}"
                        if clip_has_text(clip)
                        else "TEXT_POLICY_LOCK:visual-only-clip"
                    )
                    if text_lock not in prompt_text:
                        errors.append(f"video prompt is missing {text_lock}: {prompt_file}")
                if schema_version in THEME_STYLE_SCHEMA_VERSIONS:
                    narration_lock = style.get("narration_prompt_signature")
                    if not isinstance(narration_lock, str) or narration_lock not in prompt_text:
                        errors.append(f"video prompt is missing narration signature {narration_lock!r}: {prompt_file}")
                if director_active:
                    if DIRECTOR_LOCK not in prompt_text:
                        errors.append(f"video prompt is missing {DIRECTOR_LOCK}: {prompt_file}")
                    if isinstance(director, dict):
                        missing = missing_exact_lines(
                            prompt_text, director_video_lines(director, clip)
                        )
                        if missing:
                            errors.append(
                                f"video prompt has stale or missing director contract lines "
                                f"({len(missing)}): {prompt_file}"
                            )
                if craft_active:
                    if CRAFT_LOCK not in prompt_text:
                        errors.append(f"video prompt is missing {CRAFT_LOCK}: {prompt_file}")
                    if isinstance(paper_mechanism, dict):
                        missing = missing_exact_lines(
                            prompt_text, craft_video_lines(paper_mechanism)
                        )
                        if missing:
                            errors.append(
                                f"video prompt has stale or missing papercraft contract lines "
                                f"({len(missing)}): {prompt_file}"
                            )
                if material_provenance_active:
                    missing = missing_exact_lines(prompt_text, material_video_lines(style))
                    if missing:
                        errors.append(
                            f"video prompt has stale or missing material-provenance lines "
                            f"({len(missing)}): {prompt_file}"
                        )
                try:
                    replay_lines = video_replay_contract_lines(data, clip)
                    replay_prompt = mask_video_narration_for_contract_scan(
                        prompt_text, clip.get("voiceover")
                    )
                    conflicts = conflicting_contract_lines(replay_prompt, replay_lines)
                except (KeyError, TypeError, ValueError):
                    conflicts = []
                if conflicts:
                    errors.append(
                        f"video prompt contains conflicting or duplicate contract lines "
                        f"({len(conflicts)}): {prompt_file}"
                    )
                narration_issues = narration_block_violations(
                    prompt_text,
                    clip.get("voiceover"),
                    director_active=director_active,
                )
                if narration_issues:
                    errors.append(
                        f"video prompt has a stale, missing, or duplicate narration block: {prompt_file}"
                    )

        output_file = clip.get("output_file")
        if args.stage == "assemble" and isinstance(output_file, str) and output_file:
            if not resolve_path(base, output_file).is_file():
                errors.append(f"accepted clip file does not exist: {output_file}")

        bridge_frame = clip.get("bridge_frame")
        if (
            schema_version in MANUAL_HANDOFF_SCHEMA_VERSIONS
            and isinstance(bridge_frame, str)
            and bridge_frame
            and not is_safe_project_relative_path(bridge_frame)
        ):
            errors.append(f"{prefix}.bridge_frame must be a safe project-relative path")
        if index < len(clips) - 1 and (not isinstance(bridge_frame, str) or not bridge_frame):
            warnings.append(f"{prefix}.bridge_frame is empty; use an intentional hard cut or add a bridge path")

    if director_active and len(clips) > 1 and len(set(camera_policies)) < 2:
        variation_exception = director.get("camera_variation_exception") if isinstance(director, dict) else None
        if not (isinstance(variation_exception, str) and variation_exception.strip()):
            errors.append(
                "director.camera_variation_policy requires at least two camera policies across clips "
                "or a camera_variation_exception"
            )

    if is_number(target_duration) and clips and abs(total_duration - float(target_duration)) > 0.25:
        errors.append(
            f"clip durations total {total_duration:.2f}s, expected project target {float(target_duration):.2f}s"
        )

    if schema_version in STORYBOARD_SCHEMA_VERSIONS and isinstance(storyboard, dict) and clips:
        first_frames = clips[0].get("storyboard_frames") if isinstance(clips[0], dict) else None
        if isinstance(first_frames, list) and first_frames and isinstance(first_frames[0], dict):
            if first_frames[0].get("image_file") != storyboard.get("style_anchor_image"):
                errors.append(
                    "the first storyboard frame image_file must equal storyboard.style_anchor_image"
                )

        text_mode = storyboard.get("text_mode", ACTIVE_TEXT_MODE)
        all_beats = [
            beat
            for clip in clips
            if isinstance(clip, dict)
            for beat in clip.get("beats", [])
            if isinstance(beat, dict)
        ]
        if text_mode == ACTIVE_TEXT_MODE and not any(beat_has_text(beat) for beat in all_beats):
            errors.append(
                "adaptive-integrated requires onscreen_text on at least one content-bearing beat; do not use it as a global no-text mode"
            )
        if text_mode == "post-deterministic":
            all_frames = [
                frame
                for clip in clips
                if isinstance(clip, dict)
                for frame in clip.get("storyboard_frames", [])
                if isinstance(frame, dict)
            ]
            if not all_frames or any(frame.get("status") != "accepted" for frame in all_frames):
                errors.append(
                    "post-deterministic is retired for new work and is allowed only for fully accepted legacy storyboard packages"
                )
            else:
                warnings.append(
                    "post-deterministic is preserved only as a legacy compatibility snapshot; new or regenerated projects must use adaptive-integrated"
                )
        elif text_mode == "integrated-exact":
            warnings.append("integrated-exact is a legacy all-beats-text mode; prefer adaptive-integrated for new projects")

    if isinstance(storyboard, dict) and storyboard_frame_count:
        storyboard_budget = storyboard.get("credit_budget")
        storyboard_spent = storyboard.get("credits_spent")
        storyboard_cost = storyboard.get("credits_per_generation")
        storyboard_outputs = storyboard.get("outputs_per_prompt")
        storyboard_retries = storyboard.get("retry_allowance")
        storyboard_unit = storyboard.get("budget_unit", "credits")
        storyboard_provider = storyboard.get("provider")
        if storyboard_provider == "built-in-imagegen":
            if storyboard_unit != "generations" or storyboard_cost != 1:
                errors.append("built-in-imagegen storyboard budgeting must use one generation per frame")
            elif (
                is_number(storyboard_budget)
                and is_number(storyboard_spent)
                and storyboard_outputs == 1
                and isinstance(storyboard_retries, int)
                and not isinstance(storyboard_retries, bool)
                and storyboard_retries >= 0
            ):
                storyboard_plan = storyboard_frame_count + storyboard_retries
                storyboard_budget_value = float(storyboard_budget)
                storyboard_spent_value = float(storyboard_spent)
                if storyboard_spent_value > storyboard_budget_value:
                    errors.append(
                        f"storyboard use is {storyboard_spent_value:g} {storyboard_unit}, above the approved {storyboard_budget_value:g}"
                    )
                if storyboard_plan > storyboard_budget_value:
                    errors.append(
                        f"planned storyboards and retries require {storyboard_plan:g} {storyboard_unit}, but the approved budget is {storyboard_budget_value:g}"
                    )
                else:
                    warnings.append(
                        f"direct storyboard use is {storyboard_spent_value:g}/{storyboard_budget_value:g} {storyboard_unit}; approved maximum is {storyboard_plan:g}"
                    )
        elif is_number(storyboard_cost) and float(storyboard_cost) == 0:
            warnings.append("legacy Image 2 price is unset; confirm the visible UI price before manual submission")
        elif (
            is_number(storyboard_budget)
            and is_number(storyboard_spent)
            and is_number(storyboard_cost)
            and storyboard_outputs == 1
            and isinstance(storyboard_retries, int)
            and not isinstance(storyboard_retries, bool)
            and storyboard_retries >= 0
        ):
            storyboard_plan = (storyboard_frame_count + storyboard_retries) * float(storyboard_cost)
            storyboard_remaining = float(storyboard_budget) - float(storyboard_spent)
            if storyboard_plan > storyboard_remaining:
                errors.append(
                    f"planned storyboards require {storyboard_plan:g} {storyboard_unit}, but only {storyboard_remaining:g} remain"
                )
            else:
                warnings.append(
                    f"planned maximum storyboard use is {storyboard_plan:g} {storyboard_unit}"
                )

    if isinstance(generation, dict):
        credit_budget = generation.get("credit_budget")
        credits_spent = generation.get("credits_spent")
        credits_per_generation = generation.get("credits_per_generation")
        outputs_per_request = generation.get("outputs_per_request")
        retry_allowance = generation.get("retry_allowance")
        if (
            clips
            and is_number(credit_budget)
            and is_number(credits_spent)
            and is_number(credits_per_generation)
            and isinstance(outputs_per_request, int)
            and not isinstance(outputs_per_request, bool)
            and isinstance(retry_allowance, int)
            and not isinstance(retry_allowance, bool)
            and retry_allowance >= 0
        ):
            call_cost = float(credits_per_generation) * outputs_per_request
            remaining_credits = float(credit_budget) - float(credits_spent)
            budget_unit = generation.get("budget_unit", "credits")
            pending_statuses = {"planned", "approved", "uploading"}
            started_statuses = {
                "generating",
                "generated",
                "downloaded",
                "inspected",
                "accepted",
                "repair-needed",
            }
            pending_base = sum(
                1
                for clip in clips
                if isinstance(clip, dict) and clip.get("status") in pending_statuses
            )
            started_base = sum(
                1
                for clip in clips
                if isinstance(clip, dict) and clip.get("status") in started_statuses
            )
            repair_pending = any(
                isinstance(clip, dict) and clip.get("status") == "repair-needed"
                for clip in clips
            )
            spent_calls = int(math.floor(float(credits_spent) / call_cost + 1e-9)) if call_cost > 0 else 0
            retries_used = max(0, spent_calls - started_base)
            remaining_retries = (
                max(0, retry_allowance - retries_used)
                if pending_base > 0 or repair_pending
                else 0
            )
            required_remaining = (pending_base + remaining_retries) * call_cost
            if args.stage != "assemble" and required_remaining > remaining_credits + 1e-9:
                errors.append(
                    f"pending video generations and unused retries require {required_remaining:g} "
                    f"{budget_unit}, but only {remaining_credits:g} remain in the approved budget"
                )
            else:
                warnings.append(
                    f"remaining planned video spend is {required_remaining:g} {budget_unit}; "
                    "confirm the current UI price before the next submission"
                )

    master_voice = audio.get("master_voice_path")
    if master_voice not in (None, "") and not isinstance(master_voice, str):
        errors.append("audio.master_voice_path must be a string")
    if args.stage == "assemble" and isinstance(master_voice, str) and master_voice:
        if not resolve_path(base, master_voice).is_file():
            errors.append(f"master voice file does not exist: {master_voice}")

    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)

    if errors:
        print(f"Validation failed with {len(errors)} error(s) and {len(warnings)} warning(s).", file=sys.stderr)
        return 1
    print(f"Validation passed for stage '{args.stage}' with {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
