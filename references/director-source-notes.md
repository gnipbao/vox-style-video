# Director-plan source boundary

The schema 1.6 director contract was informed by [`Alisa0808/vox-director`](https://github.com/Alisa0808/vox-director/blob/668ec3946fe0139bc985313b15c1a300fca42f94/references/beat-layer.md) at commit `668ec3946fe0139bc985313b15c1a300fca42f94`. The upstream repository is MIT licensed.

## Mechanisms absorbed

- Record the selected narrative arc and a short reason for choosing it instead of silently assuming one fixed structure.
- Declare the opening hook type and ending behavior before storyboard generation.
- Give each beat a simple coverage label: system-wide, subject, or detail.
- Require at least two framing types per clip and at least two camera policies across a multi-clip sequence, unless a concrete exception is recorded.
- Replay the director plan and per-beat framing in storyboard and video prompts, then check those fragments at the production gate.
- Seal active director storyboard/video prompts with `canonical-exact-v1`, so the exact contract cannot be weakened by deleting the replay mode or appending a second instruction.

## What was not copied

- No upstream provider integration, automatic retry loop, voice-cloning path, API key handling, or paid generation call is included.
- Claims about any particular model, cost, speed, or availability were not adopted.
- Risky camera moves are not unlocked by the director layer; the existing safe camera-policy and motion contracts still apply.

## Merge decision

This is a `merge` into the existing Full Explainer manifest. It adds a small planning layer above the current clip and beat contracts instead of creating a competing storyboard system.
