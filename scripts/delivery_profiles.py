#!/usr/bin/env python3
"""Canonical delivery profiles shared by full-explainer media checks."""

from __future__ import annotations


DELIVERY_PROFILES = {
    "9:16": {"orientation": "vertical", "resolution": (1080, 1920)},
    "16:9": {"orientation": "horizontal", "resolution": (1920, 1080)},
    "1:1": {"orientation": "square", "resolution": (1080, 1080)},
    "3:4": {"orientation": "portrait", "resolution": (1080, 1440)},
}

EXPECTED_RATIOS = {
    ratio: profile["resolution"][0] / profile["resolution"][1]
    for ratio, profile in DELIVERY_PROFILES.items()
}
ORIENTATION_RATIOS = {
    profile["orientation"]: ratio for ratio, profile in DELIVERY_PROFILES.items()
}
RATIO_RESOLUTIONS = {
    ratio: profile["resolution"] for ratio, profile in DELIVERY_PROFILES.items()
}

