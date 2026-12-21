# vox-style-video

把一个观点、一段真人口播或一张照片，组织成可审阅、可交接的编辑式纸拼贴视频工作流。

An agent skill for original editorial paper-collage videos: planning, storyboards, manual generation handoff, local QA and assembly. Local scripts use the Python standard library; media work additionally requires FFmpeg.

本项目采用 [MIT 许可证](https://github.com/gnipbao/vox-style-video/blob/main/LICENSE)。第三方内容及用户素材的授权范围见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。本项目与 Vox / Vox Media 没有隶属或背书关系，不提供其商标、字体或素材。

## 能做什么

| 模式 | 输入 | 输出与边界 |
| --- | --- | --- |
| A-roll | 有权使用的真人口播视频 | 背景/道具纸拼贴重塑；人脸、动作与口型需人审，本地恢复原声 |
| B-roll | 主题或旁白片段 | 一句一个视觉隐喻；隐喻 → 静帧 → 视频三道批准，交付静音素材 |
| C-roll | 有权使用的人像或产品照片 | 保持照片主体，动画作用于纸世界；人像/标签漂移必须退回 |
| Full Explainer | 一个观点、受众和证据 | 导演计划、首尾分镜、配音文本、视频生成包、QA 与本地合成 |

共享 10 个视觉主题；Full Explainer 另有匹配的旁白风格和可选立体纸机关配置。完整执行规则在 [SKILL.md](SKILL.md)，数据模板在 [assets](assets)，路由示例在 [examples](examples)。

不是一键全自动视频 API：付费视频由用户在当前可用的 UI 中亲自提交。A/B/C-roll 的生成均为手动交接；Full Explainer 的直接分镜生图依赖宿主内置图像工具。没有该工具仍可离线生成计划和提示词，不会假装已生成图片。

## 5 分钟离线体验

下载源码后，进入**包含本 README 和 SKILL.md 的目录**。以下命令不联网、不上传、不调用模型，也不需要 API Key。

```bash
python3 scripts/doctor.py --planning-only
python3 scripts/run_checks.py --quick
python3 scripts/create_demo.py --output ../vox-demo
```

打开 `../vox-demo/handoff/storyboard-script.md` 查看 30 秒《三个盒子如何组成一条流程》的分镜与旁白。示例输出包含 `project.json`、6 个首尾分镜提示词、3 个视频提示词、交接文件和计划门禁报告；**不包含生成图片、视频或用户批准**。费用字段是未确认状态；技术计划通过不等于获得生成授权。

输出目录必须不存在，并且位于本 Skill 之外；重复运行请选择新目录。其它路线的起始输入和反测场景见 [examples/README.md](examples/README.md)。

## 安装到 Codex

先看将要安装的文件，再执行新装：

```bash
python3 scripts/install.py --target "${CODEX_HOME:-$HOME/.codex}/skills/vox-style-video" --dry-run
python3 scripts/install.py --target "${CODEX_HOME:-$HOME/.codex}/skills/vox-style-video"
```

安装器仅复制公开白名单载荷并核对哈希，不下载依赖，不修改宿主配置，不覆盖已有目录或符号链接。已有版本请先完整备份到 `skills/` 以外，再由你明确移走旧目录后新装；私人 `projects/` 不会被新装载荷带入。此安装步骤不改变本项目当前的许可证状态。

在宿主的 Skill 列表确认 `vox-style-video` 可见；必要时重新加载会话。其它能读 Markdown、执行 Python 的代理可以使用离线规划和本地脚本，但自动发现方式和生图工具兼容性需自行验证。

首条请求可以直接复制：

> 使用 $vox-style-video：为“如何把一个复杂流程拆成三个步骤”制作 30 秒中文、9:16、无真人出镜的纸拼贴解释视频。先给观点、证据需求、主题理由、完整旁白和预算计划，等我批准后再生成；项目写入我指定的 Skill 外目录。

## 环境与真实能力边界

- Python **3.10+**。无需 `pip install`；依赖仅为标准库和脚本同目录模块。
- 媒体检查/合成需要 PATH 中的 `ffmpeg`、`ffprobe`，以及 libx264、AAC、PNG、MJPEG 编码器和常用合成滤镜。`python3 scripts/doctor.py` 检查实际构建，不自动安装软件。
- 本地已验证环境：macOS、Python 3.14.6、FFmpeg 7.0.2。CI 配置覆盖 Linux 的 Python 3.10/3.14 和 macOS 3.14；**配置存在不等于远程 CI 已通过**。原生 Windows 尚未验证。
- 模型名、时长和宽高比是当前内置适配器的约束，不是服务商能力保证。实际模型、地区/账户可用性、价格、首尾帧槽位以用户当前界面为准。不支持的组合须调整方案或开发适配器，不能改名冒充。
- 不含自动 TTS、音乐生成、语音克隆或字幕排版。A/B/C 的 `post_text` 是交给后期的文字合同；现有合成器**不会自动把这些文字烧录到视频**。Full Explainer 的旁白一致性和短字准确性也需人审。
- 测试使用临时合成媒体：能证明数据合同、路径、门禁和媒体处理，不证明模型输出的人脸一致性、真实文字准确率、审美或观看效果。

## 验证与维护

```bash
python3 scripts/run_checks.py          # 结构 + 全部本地回归；需要 FFmpeg
python3 scripts/run_checks.py --quick  # Python/JSON/链接/公开载荷结构；不运行媒体测试
python3 scripts/run_checks.py --release # 完整回归 + LICENSE 等发布条件
```

测试会在系统临时目录生成合成素材，不操作你的项目。发布打包、失败反馈和贡献要求分别见 [RELEASING.md](RELEASING.md) 和 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 权利、隐私与来源

只上传你有权使用的肖像、产品、音频、品牌与参考材料；不得伪造证据或把生成图当作新闻照片。提示词锁和技术验证不能保证合法使用或自动保持真人身份。

本地脚本不读取 API Key、Cookie 或浏览器登录态，不自动提交付费任务。用户在外部生成 UI 上传时，适用该服务的条款与数据处理规则。分享问题时使用合成/脱敏数据，不公开真实客户素材、凭证、私有链接或本机路径。

来源与吸收边界详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。流程启发来自公开项目，不意味着上游代码、模型、素材或条款被本项目重新授权。
