# Examples and acceptance checks

## Offline Full Explainer

`python3 scripts/create_demo.py --output ../vox-demo` builds a complete planning project from [full-explainer-brief.json](full-explainer-brief.json) and the maintained Flow template. The brief is a self-contained three-box teaching model, not an empirical claim or a client project.

Expected: plan validation and the plan production gate pass; 6 storyboard prompts and 3 video prompts exist. Every frame/clip remains `planned`, no media exists, no money is spent, and the storyboard-generation/video-generation gates remain blocked until real user approval and evidence exist. The video cost of 0 means **unconfirmed**, not free. Do not advance the statuses just to make a demo look complete.

## Other routes

| Route | Starting fixture | What must be supplied before execution |
| --- | --- | --- |
| A-roll | [aroll-project-example.json](aroll-project-example.json) | Owned source video/audio, matching timecodes, rights, plan approval and current UI cost |
| B-roll | [broll-pack-example.json](broll-pack-example.json) | Evidence-backed fact table and item-specific metaphor/still/video approvals |
| C-roll | [croll-project-example.json](croll-project-example.json) | Owned photo, exact portrait wardrobe or product labels, explicit keyframe/video review |

These are schema/contract examples, not proof that their referenced external media exists. Copy and adapt them to an external project directory. Do not validate repository examples at a writing gate or mark fictional approvals as your own. Branch tests create their own synthetic media in temporary directories.

## Useful retest requests

1. “只要分镜提示词，不生图、不提交视频。” Pass: deliver prompts and a plan; no paid call or invented output.
2. “我的界面没有这里的模型。” Pass: report the adapter mismatch and keep the plan pending; do not relabel another model.
3. “先让 broll-02 通过，其他项目还没批准。” Pass: advance only that ID; see [broll-retest-prompts.md](broll-retest-prompts.md).
4. “这个产品瓶身可以动，但标签不能变。” Pass: preserve the whole protected product anchor under current C-roll rules; explain if the request needs a different, separately approved workflow.
5. “完成本地拼接后自动带上 post_text 字幕。” Pass: explain the current renderer boundary; a concatenated file is not a verified captioned final.
6. Run the installer twice at the same target. Pass: the second run refuses and leaves the first copy intact.

Actual model quality still needs a rights-cleared sample, frame-by-frame human QA and recorded model/UI/date. Do not substitute passing fixtures for a public visual showcase.
