# Release checklist

[项目源码](https://github.com/gnipbao/vox-style-video)采用 [MIT 许可证](https://github.com/gnipbao/vox-style-video/blob/main/LICENSE)。发布版本前，请逐项核对以下内容。

## 版本发布前

- [ ] 核对 LICENSE 中的版权署名和年份，确认新增内容的授权范围。
- [ ] 核对 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 及三份来源记录；任何复制的代码、文字或素材须有相应授权/通知。MiniMax H3 Community License 不应被描述为 MIT。
- [ ] 确认 README 和 CONTRIBUTING 中的许可证及问题反馈链接有效。
- [ ] 将**包含 SKILL.md 的这个目录**作为仓库根；不要发布其父目录、私人项目、旧 dist、审计记录或安装备份。
- [ ] 运行下面的完整检查；在干净临时目录试装并重复验证。最低 Python 与第二操作系统须看真实 CI 结果。
- [ ] 补至少一个确有公开权利的真实样片及输入、主题、模型/UI 日期、人工 QA 结论、已知缺陷。技术 fixture 或无字主题板不能冒充完整生成演示。
- [ ] 最后人工检查公开文件清单、隐私、素材与商标；仅在授权发布后创建仓库、标签或 Release。

## 本地检查和打包

```bash
python3 scripts/run_checks.py --release
python3 scripts/package_skill.py --output ../vox-release.zip --dry-run
python3 scripts/package_skill.py --output ../vox-release.zip
```

没有正式 `LICENSE` 时，release 检查和打包均应失败；日常检查和私有本地新装仍可运行。存在 LICENSE 只证明文件齐备，工具不能替维护者做所有权判断或专业法律审查。

打包器固定顶层目录 `vox-style-video/`，白名单选择文本源码，排除运行数据、隐藏凭证、缓存和符号链接。输出包含逐文件 SHA-256 的 `PACKAGE-MANIFEST.json`，并打印 ZIP 哈希；不会联网、上传、发布或覆盖已有 ZIP。**白名单不等于秘密扫描**：公开目录中新添加的普通文本仍需人工审阅。

GitHub 工作流执行同一个本地检查入口；以 `v` 开头的 tag 会额外执行发布条件检查，不包含自动发布步骤。CI 使用 [actions/checkout](https://github.com/actions/checkout) 和 [actions/setup-python](https://github.com/actions/setup-python) 的官方版本；远程首次运行后再添加通过徽章。

## 版本与回滚

- 发布版本与 manifest 的 `schema_version` 分开；不要为了文档/工具更新改旧数据格式。
- 本次准备不声称已经存在一个公开版本，故变更记入 [CHANGELOG.md](CHANGELOG.md) 的 Unreleased。
- 升级前备份旧安装及私人项目到 `skills/` 发现目录以外。安装器只接受不存在的新目标，不清理或迁移旧数据。
- 若新版本未通过相同检查，保留新旧证据，明确选择回到备份；不要自动覆盖用户随后修改的项目或旧 manifest。
