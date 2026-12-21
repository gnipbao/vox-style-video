#!/usr/bin/env python3
"""Load and validate the shared A-roll/B-roll/C-roll/full-explainer themes."""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any


REGISTRY_PATH = Path(__file__).resolve().parent.parent / "assets" / "theme-presets" / "registry.json"
DISTINCTIVENESS_CONTRACT_VERSION = "1.0"


@lru_cache(maxsize=1)
def load_theme_registry() -> dict[str, Any]:
    try:
        data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"theme registry does not exist: {REGISTRY_PATH}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid theme registry JSON at line {exc.lineno}: {exc.msg}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != "1.0":
        raise ValueError("theme registry must be a schema 1.0 object")
    if data.get("distinctiveness_contract_version") != DISTINCTIVENESS_CONTRACT_VERSION:
        raise ValueError(
            f"theme registry distinctiveness_contract_version must be {DISTINCTIVENESS_CONTRACT_VERSION!r}"
        )
    presets = data.get("presets")
    if not isinstance(presets, list) or not presets:
        raise ValueError("theme registry must contain a non-empty presets array")
    ids: set[str] = set()
    required_style = {
        "prompt_signature",
        "distinctiveness",
        "idiom",
        "palette",
        "palette_description",
        "typography_policy",
        "finish",
        "mood",
        "motion_energy",
        "materials",
        "background_props",
        "evidence_objects",
        "composition_by_aspect_ratio",
        "motion_grammar",
        "negative_prompt",
    }
    required_narration = {"id", "prompt_signature", "tone", "pace", "cadence", "emphasis", "avoid"}
    required_distinctiveness = {
        "prompt_signature",
        "required_visual_tokens",
        "forbidden_neighbor_tokens",
        "palette_hierarchy",
        "shape_language",
        "rendering_rule",
        "typography_signature",
    }
    records_by_id: dict[str, dict[str, Any]] = {}
    required_token_owner: dict[str, str] = {}
    for record in presets:
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            raise ValueError("every theme preset must be an object with an id")
        theme_id = record["id"]
        if theme_id in ids:
            raise ValueError(f"duplicate theme id: {theme_id}")
        ids.add(theme_id)
        records_by_id[theme_id] = record
        style = record.get("style")
        if not isinstance(style, dict) or required_style - style.keys():
            missing = sorted(required_style - set(style or {}))
            raise ValueError(f"theme {theme_id} is missing style fields: {missing}")
        if style.get("prompt_signature") != f"THEME_LOCK:{theme_id}":
            raise ValueError(f"theme {theme_id} has a mismatched prompt signature")
        distinctiveness = style.get("distinctiveness")
        if not isinstance(distinctiveness, dict) or required_distinctiveness - distinctiveness.keys():
            missing = sorted(required_distinctiveness - set(distinctiveness or {}))
            raise ValueError(f"theme {theme_id} is missing distinctiveness fields: {missing}")
        expected_distinctiveness_signature = f"DISTINCTIVENESS_LOCK:{theme_id}-v1"
        if distinctiveness.get("prompt_signature") != expected_distinctiveness_signature:
            raise ValueError(f"theme {theme_id} has a mismatched distinctiveness prompt signature")
        for field in ("required_visual_tokens", "forbidden_neighbor_tokens"):
            values = distinctiveness.get(field)
            if not isinstance(values, list) or len(values) < 3 or not all(
                isinstance(item, str) and item.strip() for item in values
            ):
                raise ValueError(f"theme {theme_id} distinctiveness {field} must contain at least three strings")
        for field in ("palette_hierarchy", "shape_language", "rendering_rule", "typography_signature"):
            if not isinstance(distinctiveness.get(field), str) or not distinctiveness[field].strip():
                raise ValueError(f"theme {theme_id} distinctiveness {field} must be a non-empty string")
        for token in distinctiveness["required_visual_tokens"]:
            normalized = token.strip().casefold()
            previous_owner = required_token_owner.get(normalized)
            if previous_owner is not None:
                raise ValueError(
                    f"required visual token {token!r} is shared by {previous_owner} and {theme_id}"
                )
            required_token_owner[normalized] = theme_id
        narration = record.get("narration_profile")
        if not isinstance(narration, dict) or required_narration - narration.keys():
            missing = sorted(required_narration - set(narration or {}))
            raise ValueError(f"theme {theme_id} is missing narration fields: {missing}")
        expected_narration_id = f"{theme_id}-narration-v1"
        if narration.get("id") != expected_narration_id:
            raise ValueError(f"theme {theme_id} has a mismatched narration profile id")
        if narration.get("prompt_signature") != f"NARRATION_LOCK:{expected_narration_id}":
            raise ValueError(f"theme {theme_id} has a mismatched narration prompt signature")
        for field in ("tone", "pace", "cadence", "emphasis"):
            if not isinstance(narration.get(field), str) or not narration[field].strip():
                raise ValueError(f"theme {theme_id} narration {field} must be a non-empty string")
        avoid = narration.get("avoid")
        if not isinstance(avoid, list) or not avoid or not all(
            isinstance(item, str) and item.strip() for item in avoid
        ):
            raise ValueError(f"theme {theme_id} narration avoid must be a non-empty string array")

    neighbor_pairs = data.get("distinctiveness_neighbor_pairs")
    if not isinstance(neighbor_pairs, list) or not neighbor_pairs:
        raise ValueError("theme registry must declare distinctiveness_neighbor_pairs")
    seen_pairs: set[tuple[str, str]] = set()
    covered_ids: set[str] = set()
    for pair in neighbor_pairs:
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(item, str) for item in pair):
            raise ValueError("each distinctiveness neighbor pair must contain exactly two theme ids")
        left_id, right_id = pair
        if left_id == right_id or left_id not in ids or right_id not in ids:
            raise ValueError(f"invalid distinctiveness neighbor pair: {pair}")
        normalized_pair = tuple(sorted((left_id, right_id)))
        if normalized_pair in seen_pairs:
            raise ValueError(f"duplicate distinctiveness neighbor pair: {pair}")
        seen_pairs.add(normalized_pair)
        covered_ids.update(pair)
        left = records_by_id[left_id]["style"]["distinctiveness"]
        right = records_by_id[right_id]["style"]["distinctiveness"]
        left_required = {item.casefold() for item in left["required_visual_tokens"]}
        right_required = {item.casefold() for item in right["required_visual_tokens"]}
        left_forbidden = {item.casefold() for item in left["forbidden_neighbor_tokens"]}
        right_forbidden = {item.casefold() for item in right["forbidden_neighbor_tokens"]}
        if not left_required & right_forbidden or not right_required & left_forbidden:
            raise ValueError(
                f"neighbor themes {left_id} and {right_id} must forbid at least one required token from each other"
            )
    if covered_ids != ids:
        raise ValueError(f"distinctiveness neighbor pairs do not cover themes: {sorted(ids - covered_ids)}")
    return data


def available_theme_ids(track: str | None = None, aspect_ratio: str | None = None) -> list[str]:
    ids: list[str] = []
    for record in load_theme_registry()["presets"]:
        if track and track not in record.get("supported_tracks", []):
            continue
        if aspect_ratio and aspect_ratio not in record.get("supported_aspect_ratios", []):
            continue
        ids.append(record["id"])
    return ids


def resolve_theme(theme_id: str, track: str, aspect_ratio: str) -> dict[str, Any]:
    record = next(
        (item for item in load_theme_registry()["presets"] if item.get("id") == theme_id),
        None,
    )
    if record is None:
        raise ValueError(f"unknown theme {theme_id!r}; available: {available_theme_ids(track, aspect_ratio)}")
    if track not in record.get("supported_tracks", []):
        raise ValueError(f"theme {theme_id!r} does not support track {track!r}")
    if aspect_ratio not in record.get("supported_aspect_ratios", []):
        raise ValueError(f"theme {theme_id!r} does not support aspect ratio {aspect_ratio!r}")
    resolved = deepcopy(record)
    resolved["style"]["composition"] = resolved["style"]["composition_by_aspect_ratio"][aspect_ratio]
    return resolved


def render_narrator_contract(record: dict[str, Any]) -> str:
    """Render one registered narration profile as a replayable prompt contract."""

    profile = record["narration_profile"]
    return (
        f"{profile['prompt_signature']}; tone: {profile['tone']}; pace: {profile['pace']}; "
        f"cadence: {profile['cadence']}; emphasize: {profile['emphasis']}; "
        f"avoid: {', '.join(profile['avoid'])}; preserve the project's declared language and factual wording"
    )


def render_distinctiveness_contract(
    theme_style: dict[str, Any],
    *,
    application_scope: str,
    minimum_required: int = 3,
    typography_mode: str = "only when exact text is explicitly approved",
) -> list[str]:
    """Render a track-aware anti-convergence contract for one registered theme."""

    distinctiveness = theme_style.get("distinctiveness")
    if not isinstance(distinctiveness, dict):
        raise ValueError("registered theme is missing its distinctiveness contract")
    required = distinctiveness["required_visual_tokens"]
    if not 1 <= minimum_required <= len(required):
        raise ValueError("minimum_required must fit the registered required_visual_tokens")
    return [
        distinctiveness["prompt_signature"],
        f"Distinctiveness scope: {application_scope}",
        f"Required visual tokens — visibly express at least {minimum_required}: {', '.join(required)}.",
        f"Palette hierarchy: {distinctiveness['palette_hierarchy']}.",
        f"Shape language: {distinctiveness['shape_language']}.",
        f"Rendering rule: {distinctiveness['rendering_rule']}.",
        f"Neighbor-theme exclusions: {', '.join(distinctiveness['forbidden_neighbor_tokens'])}.",
        f"Typography signature ({typography_mode}): {distinctiveness['typography_signature']}.",
    ]


def verify_embedded_theme(style: Any, track: str, aspect_ratio: str) -> list[str]:
    if not isinstance(style, dict):
        return ["style must be an object"]
    theme_id = style.get("theme_id")
    signature = style.get("theme_prompt_signature")
    embedded = style.get("theme")
    if not isinstance(theme_id, str) or not theme_id:
        return ["style.theme_id must be a non-empty string"]
    try:
        expected = resolve_theme(theme_id, track, aspect_ratio)
    except ValueError as exc:
        return [str(exc)]
    errors: list[str] = []
    if style.get("theme_registry_version") != "1.0":
        errors.append("style.theme_registry_version must be '1.0'")
    distinctiveness_version = style.get("theme_distinctiveness_contract_version")
    if distinctiveness_version not in (None, DISTINCTIVENESS_CONTRACT_VERSION):
        errors.append(
            "style.theme_distinctiveness_contract_version must be '1.0' when declared"
        )
    if signature != expected["style"]["prompt_signature"]:
        errors.append("style.theme_prompt_signature does not match the registered theme")
    if embedded is not None:
        if not isinstance(embedded, dict):
            errors.append("style.theme must be an object when embedded")
            return errors
        for field, expected_value in expected["style"].items():
            if field == "distinctiveness" and distinctiveness_version is None and field not in embedded:
                continue
            if embedded.get(field) != expected_value:
                errors.append(f"style.theme.{field} does not match the registered theme")
    return errors
