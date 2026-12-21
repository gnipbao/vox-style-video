#!/usr/bin/env python3
"""Shared opt-in director and papercraft production-profile contracts."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


DIRECTOR_CONTRACT_VERSION = "vox-director-plan-v1"
DIRECTOR_LOCK = f"DIRECTOR_PLAN_LOCK:{DIRECTOR_CONTRACT_VERSION}"
DIRECTOR_ARCS = frozenset(
    {"hook_payoff", "how_it_works", "myth_buster", "timeline", "pas", "bab", "man_in_hole"}
)
HOOK_TYPES = frozenset(
    {"pattern_interrupt", "surprising_stat", "direct_question", "mistake_callout", "outcome_tease"}
)
ENDING_TYPES = frozenset({"hard_cut", "quick_cta", "loop_close"})
FRAMING_TYPES = frozenset({"system-wide", "subject", "detail"})
DIRECTOR_COVERAGE_POLICY = "at-least-two-framing-types-per-clip"
DIRECTOR_CAMERA_VARIATION_POLICY = "not-all-clips-identical"
MOTION_LOCK = "MOTION_CONTRACT_LOCK:vox-paper-motion-v1"
CANONICAL_PROMPT_REPLAY_MODE = "canonical-exact-v1"

CRAFT_PROFILE_ID = "papercraft-diorama-stop-motion-v1"
CRAFT_LOCK = f"PAPERCRAFT_PHYSICS_LOCK:{CRAFT_PROFILE_ID}"
MATERIAL_PROVENANCE_LOCK = "MATERIAL_PROVENANCE_LOCK:registered-theme-and-anchor-v1"
MATERIAL_SUBSTITUTION_LOCK = (
    "MATERIAL_SUBSTITUTION_LOCK:preserve-approved-aging-reject-unapproved-distress-v1"
)
PAPER_CONTACT_SEQUENCE_LOCK = (
    "PAPER_CONTACT_SEQUENCE_LOCK:step-contact-single-rebound-press-settle-v1"
)
CRAFT_MECHANISMS = frozenset({"hinge", "pull-tab", "slider", "rotating-disc"})
PAPER_MECHANISM_FIELDS = (
    "target_layer",
    "stepped_motion",
    "micro_rebound",
    "settle_lock",
)
PAPER_MECHANISM_POLICY_VALUES = {
    "stepped_motion": "deliberate-stepped-increments",
    "micro_rebound": "at-most-one-restrained-after-contact",
    "settle_lock": "press-flat-settle-before-next-action",
}
DEPTH_PLAN_FIELDS = (
    "foreground_occluder",
    "midground_knowledge_object",
    "background_support",
    "far_background_field",
    "shadow_interaction",
)


@lru_cache(maxsize=1)
def craft_negative_rules() -> tuple[str, ...]:
    path = (
        Path(__file__).resolve().parents[1]
        / "assets"
        / "craft-profiles"
        / f"{CRAFT_PROFILE_ID}.json"
    )
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot load papercraft production profile: {exc}") from exc
    rules = profile.get("negative_prompt") if isinstance(profile, dict) else None
    if (
        not isinstance(profile, dict)
        or profile.get("id") != CRAFT_PROFILE_ID
        or profile.get("prompt_signature") != CRAFT_LOCK
        or profile.get("mechanism_field_contract") != PAPER_MECHANISM_POLICY_VALUES
        or not isinstance(rules, list)
        or not rules
        or not all(isinstance(rule, str) and rule.strip() for rule in rules)
    ):
        raise ValueError(
            "papercraft production profile has an invalid id, signature, mechanism contract, or negative_prompt"
        )
    return tuple(rule.strip() for rule in rules)


def director_contract_active(project: dict[str, Any]) -> bool:
    gate = project.get("production_gate")
    return (
        isinstance(gate, dict) and gate.get("director_contract_required") is True
    ) or "director" in project


def craft_profile_active(style: dict[str, Any]) -> bool:
    return "craft_profile_id" in style or "craft_prompt_signature" in style


def craft_contract_fields_present(project: dict[str, Any]) -> bool:
    clips = project.get("clips")
    if not isinstance(clips, list):
        return False
    for clip in clips:
        if not isinstance(clip, dict):
            continue
        if "paper_mechanism" in clip:
            return True
        beats = clip.get("beats")
        if isinstance(beats, list) and any(
            isinstance(beat, dict) and "depth_plan" in beat for beat in beats
        ):
            return True
    return False
