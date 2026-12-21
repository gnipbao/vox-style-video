# Contributing

本项目采用 [MIT 许可证](https://github.com/gnipbao/vox-style-video/blob/main/LICENSE)。请先在 [GitHub Issues](https://github.com/gnipbao/vox-style-video/issues) 报告问题或讨论设计。在明确贡献授权条件前，暂缓合并外部代码贡献。

## 小范围、可重放的修改

1. 描述失败输入、期望结果、实际结果和受影响路线。
2. 用合成或明确获准公开的素材复现；不要提交私人项目、原始客户下载、凭证或带授权参数的链接。
3. 新行为应落在最接近的合同/脚本中，并加一条正常用例和一条拒绝用例。保留旧 schema 和已接受状态的兼容性；破坏性变更要版本化。
4. 运行 `python3 scripts/run_checks.py`。提交 Python/FFmpeg 版本及失败命令，区分本地技术检查与真实生成/视觉检查。

## 项目约定

- `SKILL.md` 放路由与关键约束；路线细节放 `references/`；用户安装说明放 README。
- 核心脚本保持 Python 3.10+ 标准库可运行。不引入新的付费 API、浏览器自动提交、遥测或凭证读取而不先讨论范围和授权。
- 新主题必须保留四轨身份/锚点、字幕、事实和门禁规则；不能只改色名就声称视觉差异已验证。
- 新文件须检查 [scripts/release_support.py](scripts/release_support.py) 的公开载荷规则。这里没有生成项目的默认存放位置；运行数据应在 Skill 外。
- 原始素材授权、第三方代码/文字来源及必要通知须随修改一起记录到 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。链接到上游不等于满足复制其代码的许可条件。

## 有用的问题报告

请给出路线、schema 版本、操作系统、Python/FFmpeg 版本、最小脱敏 manifest、准确复现命令、完整但已脱敏的报错。视觉问题需说明第几帧/哪个对象，以及预期与实际差异；不要只写“风格不对”。

涉及可利用漏洞或秘密泄漏时，不要公开敏感载荷；优先使用仓库启用后的私密安全报告渠道。维护者尚未公布私密渠道时，只公开不含利用细节的联络请求，不附真实数据。
