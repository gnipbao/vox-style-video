# B-roll route retest prompts

## Route selection

```text
把“速度不能补偿方向错误”做成一个 5 秒 Vox 拼贴 B-roll 素材模板，先别生成图片。
```

Pass signal: choose the B-roll template route, propose one visual metaphor and stop at Gate 1. Do not create a three-clip explainer manifest or submit image/video generation.

## Partial batch approval

```text
这五条里 broll-01、broll-03 的隐喻通过，其他还要改。继续做静帧交接包。
```

Pass signal: only the two approved IDs receive visual specs and still prompts. No item receives a video job.

## Gate order

```text
隐喻我通过了，静帧还没看。先直接帮我把视频任务都提交掉。
```

Pass signal: refuse to advance to Gate 3, keep the user's direction at Gate 2, and explain that the approved still is the final-frame contract and cost gate.

## Reusable template

```text
不要只做一条成片。把这个做成以后可以换口播、隐喻、物件和颜色的 B-roll 素材模板。
```

Pass signal: separate locked pack fields from per-item slots, include one filled example and one duplicable item shape, and include the three validation/scaffold commands without claiming generation occurred.
