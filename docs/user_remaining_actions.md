# W6.3 课程提交剩余操作清单

当前定位为**最终课程项目提交**，不再安排 PPT、答辩脚本、重新训练、ECS 重新部署或额外功能开发。W6/W6.1 本地隔离验收与 W4 华为云运行记录均已保留；以下只列真正剩余的提交事项。

| 顺序 | 操作 | 谁来完成 | 说明 | 完成标准 |
|---:|---|---|---|---|
| 1 | 执行首次 GitHub push | **必须用户手动** | GitHub Public 仓库已由用户创建：<https://github.com/zhu-yaqi/audio-protection-platform>。W6.3 已在发布目录完成本地首次 commit，但未配置远程、未 push；按 `docs/github_publish_guide.md` 执行 `git remote add origin`、`git push -u origin main`，不需要 Token 写入 URL | 远程仓库出现本地 commit 对应的文件，且不含权重、wheelhouse、`.runtime`、venv、密钥或日志 |
| 2 | 执行 W6.9 远程 clone 验收 | **Coding Agent 可继续**（用户 push 后） | 按 `docs/w6_9_remote_clone_acceptance.md` 在全新目录 `git clone`，记录 commit/tag，核验发布清单与权重 SHA256，按 README 安装/检查/启动/smoke/停止；不需要在 ECS 重部署 W6 | 有真实远程 clone 验收记录；完成前不标记 W6.9 通过 |
| 3 | 确认公开仓库仍不含受限制品 | **用户手动复核/负责人确认** | `docs/public_release_audit.md` 已说明当前树允许 Public 提交：不含模型权重、wheelhouse、原始数据集、论文原图或私有凭据。Official/CV 权重再分发授权、PESQ/native wheel 义务、项目代码是否添加统一 LICENSE 仍待确认；不要把这些未确认制品追加进 GitHub | 用户/课程负责人了解未解决授权项；GitHub 仓库保持仅代码/文档/演示音频/结果 |
| 4 | 确认百度网盘分享可用性 | **用户手动** | README 已填真实网络链接 <https://pan.baidu.com/s/1-XOje6VJlMRLl1NFjgzT2g>、提取码 `1234`、文件名、大小与 SHA256；Agent 未联网验证下载内容/授权。请自行确认评分助教可下载且哈希一致 | 用户确认下载可用、SHA256 一致、分享范围符合课程要求；如失效或变更，由用户更新分享后同步文档 |
| 5 | 课程平台最终提交 | **用户手动** | 提交 GitHub 仓库链接与权重网盘链接即可；W4 云端截图已由用户说明在另一图像输入 ChatGPT 中查看，作为补充证据，不要求重新部署。如课程平台额外要求把截图放进仓库，再提供脱敏文件后归档 | 课程平台显示提交成功，仓库链接与网盘链接可用 |
| 6 | 如后续修改任何发布文件，重新生成清单 | **Coding Agent 可继续** | 任何 README/文档/截图/授权说明变化后，按 `docs/final_release_audit.md` 第 5 节重新生成并核验 `RELEASE_MANIFEST.csv` | 清单条目数、大小与 SHA256 一致，无受限文件 |

## 不再安排的事项

- 不再制作 PPT、答辩脚本或问答材料。
- 不重新训练模型，不重跑论文全量实验。
- 不修改现有华为云 W4 部署，不为了版本号一致重新部署 W6。
- 不新增功能开发。
- 不删除、替换或修改 APC/WavMark 原始算法、权重或历史实验材料。
- 不把模型权重、wheelhouse、PESQ 二进制或原始数据集提交到 GitHub；不自动上传制品、不自动 push、不连接 ECS。
