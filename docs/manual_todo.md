# 最终课程提交待办（W6.3）

完整说明见 [user_remaining_actions.md](user_remaining_actions.md)。本轮只保留实际课程提交事项；不再安排 PPT、答辩、重新训练、重新部署或新功能。

- [ ] 按 [github_publish_guide.md](github_publish_guide.md) 把已完成的本地首次 commit 推送到 Public 仓库 <https://github.com/zhu-yaqi/audio-protection-platform>；确认仓库不含权重、wheelhouse、`.runtime`、venv、真实密码/密钥。
- [ ] push 完成后，由 Coding Agent 按 [w6_9_remote_clone_acceptance.md](w6_9_remote_clone_acceptance.md) 执行 W6.9 真实远程 clone 验收；完成前不标通过。
- [ ] 阅读 [public_release_audit.md](public_release_audit.md) 与 [third_party_licenses.md](third_party_licenses.md)：当前 GitHub 树不含受限制品，但 Official/CV 权重再分发授权、PESQ/native wheel 义务与项目代码是否添加统一 LICENSE 仍待确认；不要向 GitHub 追加未确认授权的权重或 wheelhouse。
- [ ] 自行验证百度网盘分享（<https://pan.baidu.com/s/1-XOje6VJlMRLl1NFjgzT2g>，提取码 `1234`）可下载 `audio-protection-weights-v1.0.zip`、SHA256 为 `0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`、包内无私有文件。
- [ ] 在课程平台提交 GitHub 仓库链接与网盘链接；W4 云端截图已由用户说明在另一图像输入 ChatGPT 中查看，作为补充证据，不要求重新部署 ECS，也不要求本工作区伪造归档。
- [ ] 如后续修改任何文件，重新生成并核验 `RELEASE_MANIFEST.csv`（命令见 [final_release_audit.md](final_release_audit.md) 第 5 节）。

完成后请妥善保管 `.runtime` 中的账号/密钥；不要将其提交到 Git 或公开网盘。W4 云端结果与 W6.1 本地结果必须保持分开引用。
