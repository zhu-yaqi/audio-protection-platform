# GitHub Public 仓库首次推送与 W6.9 验收指南（W6.3）

用户已手动创建 **Public** 仓库：

- 仓库页面：<https://github.com/zhu-yaqi/audio-protection-platform>
- Remote：`https://github.com/zhu-yaqi/audio-protection-platform.git`

W6.3 已在发布目录完成公开审计、URL 替换、`.gitignore` 完善、`RELEASE_MANIFEST.csv` 重建，并在不修改原项目 Git 状态的前提下完成本地首次 commit。**尚未配置远程、未执行 GitHub push、未使用 GitHub 账号或 Token、未连接 ECS。** 当前树公开审计见 [public_release_audit.md](public_release_audit.md)：不含模型权重、wheelhouse、原始数据集、论文原图或私有凭据。

## 1. 推送前确认

1. 阅读 [public_release_audit.md](public_release_audit.md) 与 [third_party_licenses.md](third_party_licenses.md)：当前 GitHub 树允许 Public 提交，但 Official/CV 权重再分发授权、PESQ/native wheel 义务与项目自写代码统一 `LICENSE` 仍未最终确认；不要把这些受限制品加入 Git。
2. 权重仍只通过用户提供的百度网盘分享：<https://pan.baidu.com/s/1-XOje6VJlMRLl1NFjgzT2g>，提取码 `1234`。本 Agent 未联网验证下载内容或授权。
3. 确认本地仓库状态：

```bash
cd /path/to/audio-protection-platform
git status --short
git log -1 --oneline
git remote -v
```

预期：`git status --short` 无未提交发布文件；`git log -1` 显示 W6.3 本地提交；尚未配置远程（`git remote -v` 为空）。如果目录已有远程或你不在本机，按实际路径/远程调整。

## 2. 用户手动执行首次推送

在实验室 Ubuntu 普通用户终端执行；不要激活项目 `.venv`，不要把 GitHub Token 写入 remote URL、命令历史或文档。

```bash
cd /path/to/audio-protection-platform
git remote add origin https://github.com/zhu-yaqi/audio-protection-platform.git
git remote -v
git branch -M main
git push -u origin main
git tag -a v1.0 -m "APC + WavMark course release v1.0"
git push origin v1.0
```

- 若 `git remote add` 提示 `origin` 已存在，先 `git remote -v` 检查，不要重复添加或改错地址。
- 认证方式使用用户自己的 GitHub 凭据管理器、浏览器登录/SSH key；不要把 Token 写进 URL。
- 推送后刷新仓库页面，确认没有权重、wheelhouse、`.runtime`、venv、账号密码、密钥、日志或大文件；README 图片与链接可正常加载。
- 若后续修改任何文件，按 `docs/final_release_audit.md` 第 5 节重新生成 `RELEASE_MANIFEST.csv` 并提交/推送。

## 3. Push 后执行 W6.9 真实远程 clone 验收

完整流程见 [w6_9_remote_clone_acceptance.md](w6_9_remote_clone_acceptance.md)。概要：在全新临时目录 clone、记录 commit/tag、核验清单与权重包 SHA256、按 README 安装精确 Python/权重/环境、启动并运行真实 HTTP smoke、停止服务并保存脱敏证据。W6.9 当前**未执行**；不需要在 ECS 重新部署 W6。

## 4. 当前剩余提交事项

1. 用户手动执行上面的首次 push（含可选 tag `v1.0`）。
2. Push 后由 Coding Agent 执行 W6.9 远程 clone 验收。
3. 用户自行确认百度网盘分享可下载、SHA256 一致、分享范围符合课程要求。
4. 用户在课程平台提交 GitHub 仓库链接与网盘链接。

不再准备 PPT、答辩脚本，不重新训练，不修改或重新部署现有 ECS W4 服务，不新增功能。
