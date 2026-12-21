#!/usr/bin/env python3
"""List or rank the shared four-track Vox theme presets."""

from __future__ import annotations

import argparse
import json

from theme_presets import load_theme_registry


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--track", choices=("a-roll", "b-roll-template", "c-roll", "full-explainer"))
    parser.add_argument("--aspect-ratio", choices=("9:16", "16:9", "1:1", "3:4"))
    parser.add_argument("--topic", help="Rank candidates by Chinese or English topic keywords.")
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--json", action="store_true", dest="as_json")
    return parser.parse_args()


def score(record: dict, topic: str) -> int:
    lowered = topic.casefold()
    return sum(1 for keyword in record.get("keywords", []) if str(keyword).casefold() in lowered)


def main() -> int:
    args = parse_args()
    records = [
        record
        for record in load_theme_registry()["presets"]
        if (not args.track or args.track in record["supported_tracks"])
        and (not args.aspect_ratio or args.aspect_ratio in record["supported_aspect_ratios"])
    ]
    if args.topic:
        ranked = [(score(record, args.topic), index, record) for index, record in enumerate(records)]
        ranked.sort(key=lambda item: (-item[0], item[1]))
        records = [record for _, _, record in ranked[: max(args.limit, 1)]]
    if args.as_json:
        print(
            json.dumps(
                [
                    {
                        "id": record["id"],
                        "label": record["label"],
                        "recommended_topics": record["recommended_topics"],
                        "motion_energy": record["style"]["motion_energy"],
                        "narration_profile_id": record["narration_profile"]["id"],
                        "narration_tone": record["narration_profile"]["tone"],
                        "narration_pace": record["narration_profile"]["pace"],
                        "distinctiveness_lock": record["style"]["distinctiveness"]["prompt_signature"],
                        "required_visual_tokens": record["style"]["distinctiveness"]["required_visual_tokens"],
                        "typography_signature": record["style"]["distinctiveness"]["typography_signature"],
                    }
                    for record in records
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for record in records:
            print(
                f"{record['id']}\t{record['label']}\t"
                f"{', '.join(record['recommended_topics'])}\tmotion={record['style']['motion_energy']}\t"
                f"narration={record['narration_profile']['tone']} / {record['narration_profile']['pace']}\t"
                f"visual={' | '.join(record['style']['distinctiveness']['required_visual_tokens'])}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
