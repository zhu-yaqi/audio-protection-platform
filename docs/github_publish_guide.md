# GitHub 推送记录与 W6.9 验收后推送指南

用户已手动创建 **Public** 仓库：

- 仓库页面：<https://github.com/zhu-yaqi/audio-protection-platform>
- Remote：`https://github.com/zhu-yaqi/audio-protection-platform.git`

## 1. 已完成状态

- W6.3 公开审计、URL 替换、`.gitignore` 完善、清单重建与本地首次 commit 已完成。
- 用户已完成首次 GitHub push；2026-12-26 W6.9 从该 Public 远程仓库真实 clone 并验收通过：
  - 远程 `main` commit：`de79bd542ac3b44c3e9d319b64d36dc4b35a8523`（`Prepare APC + WavMark course release (W6.3)`）；
  - 远程 tag：验收时未观察到 `v1.0`；
  - 验收结论与细节见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md)。
- 当前发布目录新增了 W6.9 验收报告/JSON、同步了文档并重建了 `RELEASE_MANIFEST.csv`，形成**一个本地 W6.9 记录 commit**，尚未 push。该 commit 只包含文档/验收记录与清单，不修改运行代码、算法或权重。
- 当前树公开审计见 [public_release_audit.md](public_release_audit.md)：不含模型权重、wheelhouse、原始数据集、论文原图或私有凭据。

## 2. 推送 W6.9 验收记录 commit

在实验室 Ubuntu 普通用户终端执行；不要激活项目 `.venv`，不要把 GitHub Token 写入 remote URL、命令历史或文档。

```bash
cd /path/to/audio-protection-platform
git status --short
git log -3 --oneline
git remote -v
git push origin main
# 可选：首次推送时未创建 tag，如课程提交需要可补建并推送
git tag -a v1.0 -m "APC + WavMark course release v1.0"
git push origin v1.0
```

- 若 `git remote -v` 为空，先按 `git remote add origin https://github.com/zhu-yaqi/audio-protection-platform.git` 添加；若已有 origin，确认地址正确，不要重复添加或改错地址。
- 认证方式使用用户自己的 GitHub 凭据管理器、浏览器登录/SSH key；不要把 Token 写进 URL。
- 推送后刷新仓库页面，确认没有权重、wheelhouse、`.runtime`、venv、账号密码、密钥、日志或大文件；README 图片与链接可正常加载；W6.9 报告/JSON 已出现。
- 若后续修改任何文件，按 `docs/final_release_audit.md` 第 5 节重新生成 `RELEASE_MANIFEST.csv` 并提交/推送；如修改运行代码、安装脚本或模型/权重，应重新执行相应验收，不得只改文档后宣称新版本通过。

## 3. 当前剩余提交事项

1. 用户手动执行上面的 W6.9 记录 commit push（可选 tag `v1.0`）。
2. 用户自行确认百度网盘分享可下载、SHA256 一致、分享范围与授权符合课程要求。W6.9 使用工作区本地同哈希权重副本，未替用户验证网盘下载。
3. 用户在课程平台提交 GitHub 仓库链接与网盘链接。
4. 如课程负责人要求，再确认 Official/CV 权重再分发、PESQ/native wheel 合规、项目统一 LICENSE 与 W4 云端截图归档等可选事项；这些不影响当前 Public 仓库树，但不要向 GitHub 追加未确认授权的制品。

不再准备 PPT、答辩脚本，不重新训练，不修改或重新部署现有 ECS W4 服务，不新增功能。
