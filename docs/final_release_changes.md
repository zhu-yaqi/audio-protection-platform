# 本轮发布文件变更清单（W6.1 / W6.2 / W6.3）

本文件保留 W6.1/W6.2 的变更记录，并追加 W6.3 相对 W6.2 清单的变更；原有文件无删除。本文件由最终 `RELEASE_MANIFEST.csv` 一并列入（不包含清单自身）。

## W6.3 相对 W6.2 清单的变化

### 修改文件（17）

- `.gitignore`（补充权重、wheelhouse、运行时、缓存、日志、密钥/凭据、训练数据集与临时文件规则）
- `README.md`（真实 GitHub Public URL、clone 命令、外部截图查看说明、剩余状态）
- `docs/clean_install_test_report.md`
- `docs/cloud_deployment.md`
- `docs/cloud_evidence_collection_guide.md`
- `docs/cloud_w4_acceptance_report.md`
- `docs/experiment_results.md`
- `docs/final_release_audit.md`
- `docs/final_release_changes.md`（本文件）
- `docs/github_publish_guide.md`
- `docs/images/cloud-w4/README.md`
- `docs/manual_todo.md`
- `docs/submission_audit.md`
- `docs/third_party_licenses.md`
- `docs/user_remaining_actions.md`
- `docs/w6_9_remote_clone_acceptance.md`
- `results/deployment/cloud_w4_acceptance_summary.json`

### 新增文件（1）

- `docs/public_release_audit.md`

### W6.3 验证摘要

- 正式仓库 URL 已写入 README/发布指南：<https://github.com/zhu-yaqi/audio-protection-platform>（Public）；README 中两处 clone 命令使用 `https://github.com/zhu-yaqi/audio-protection-platform.git`；未执行 GitHub push。
- 公开审计通过当前树：APC BSD-2-Clause、WavMark MIT、LibriSpeech CC BY 4.0 署名及衍生说明、项目自有结果/截图可公开；发布目录不含模型权重、wheelhouse、PESQ 二进制、原始数据集、论文原图、凭据或运行时。Official/CV 权重再分发授权、PESQ/native wheel 义务与项目统一 LICENSE 仍待确认，均不随 GitHub 仓库发布。
- 保留 W4 华为云文字记录、外部图像输入 ChatGPT 查看截图说明、CV 云端单次失败与 W4/W6 音频差异分析；本工作区未收到截图文件，未伪造归档或宣称本工作区视觉验收。W6.1 本地结果不变。
- `.gitignore` 覆盖模型权重、运行时、虚拟环境、缓存、日志、私钥、密码/凭据、训练数据集、wheelhouse 和临时文件；实际暂存文件清单已检查。
- 最终发布目录重新生成并核验 `RELEASE_MANIFEST.csv`；本地首次 commit 由 W6.3 完成，实际 commit ID 记录在最终交付报告，不写回仓库以避免自引用。

---

## W6.2 相对 W6.1 清单的变化

### 修改文件（13）

- `README.md`
- `docs/clean_install_test_report.md`
- `docs/cloud_deployment.md`
- `docs/cloud_evidence_collection_guide.md`
- `docs/cpu_install.md`
- `docs/experiment_results.md`
- `docs/final_release_audit.md`
- `docs/final_release_changes.md`（本文件）
- `docs/github_publish_guide.md`
- `docs/manual_todo.md`
- `docs/submission_audit.md`
- `docs/third_party_licenses.md`
- `docs/user_remaining_actions.md`

### 新增文件（4）

- `docs/cloud_w4_acceptance_report.md`
- `docs/images/cloud-w4/README.md`（截图目录说明；尚无截图文件）
- `docs/w6_9_remote_clone_acceptance.md`
- `results/deployment/cloud_w4_acceptance_summary.json`

### W6.2 验证摘要

- 权重 ZIP 实际大小 41,359,714 bytes、SHA256 与 README 一致；内部仅 2 个权重 + README/SHA256SUMS/weights_manifest；解包 `sha256sum -c` 与临时目录 `install_weights.py` 安装/复检通过。
- 新增云端证据与差异分析已通过 JSON/链接检查；W4 云端截图文件未收到（0 张），未视觉复核；W6.9 未执行，GitHub 仓库 URL 仍为占位符。
- 最终检查：59 Python AST、11 shell `bash -n`、1 JS `node --check`、53 文档 bash 代码块、85 相对 Markdown 链接、22 案例来源哈希、16 W6 截图哈希均通过；无 symlink/`.git`/runtime/venv/权重/wheelhouse；敏感扫描未发现真实凭据（5 处代码变量名误报已人工核对）。
- `RELEASE_MANIFEST.csv` 最终重新生成并复核：212 条记录，加清单自身共 213 个文件。

---

## W6.1 相对上一版清单的变化

## 修改文件

- `.gitignore`
- `README.md`
- `assets/audio/LibriSpeech_ATTRIBUTION.txt`
- `deployment/config/cases_data.json`
- `docs/clean_install_test_report.md`
- `docs/cloud_deployment.md`
- `docs/cpu_install.md`
- `docs/experiment_results.md`
- `docs/github_publish_guide.md`
- `docs/manual_todo.md`
- `docs/submission_audit.md`
- `docs/third_party_licenses.md`
- `results/deployment/browser_acceptance_summary.json`
- `scripts/check_env.sh`
- `scripts/install_python.sh`
- `scripts/prepare_wheelhouse.sh`
- `scripts/setup_cpu.sh`
- `RELEASE_MANIFEST.csv`（最终重新生成；不包含自身）

## 新增文件

- `docs/cloud_evidence_collection_guide.md`
- `docs/final_release_audit.md`
- `docs/images/w6-final/01_login_page.png`
- `docs/images/w6-final/02_admin_login_home.png`
- `docs/images/w6-final/03_apc_sign.png`
- `docs/images/w6-final/04_apc_valid_verify.png`
- `docs/images/w6-final/05_apc_unsigned_verify.png`
- `docs/images/w6-final/06_official_encode.png`
- `docs/images/w6-final/07_official_browser_download.png`
- `docs/images/w6-final/08_official_decode.png`
- `docs/images/w6-final/09_wavmark_cv_encode.png`
- `docs/images/w6-final/10_wavmark_cv_browser_download.png`
- `docs/images/w6-final/11_wavmark_cv_decode.png`
- `docs/images/w6-final/12_cases.png`
- `docs/images/w6-final/13_admin_logout.png`
- `docs/images/w6-final/14_teacher_login_home.png`
- `docs/images/w6-final/15_teacher_cases.png`
- `docs/images/w6-final/16_teacher_final_logout.png`
- `docs/permissions_audit.md`
- `docs/user_remaining_actions.md`
- `results/deployment/browser_acceptance_baseline.json`
- `results/deployment/permissions_http_check.json`
- `results/deployment/python_install_acceptance.json`
- `results/deployment/w61_http_smoke.json`
- `results/deployment/wheel_license_inventory.csv`
- `docs/final_release_changes.md`（本文件）

## W6.1 验证摘要

- GUI 后真实 HTTP smoke 两次通过：38.185 s 与同步最新脚本后的最终 34.468 s；APC 正确/错误验证、Official/CV BER 0.0%/Exact=true、SNR/PESQ 实测见 `results/deployment/w61_http_smoke.json`。
- 最终隔离服务与浏览器测试进程已停止，8123/4444 无监听；发布目录不含 `.runtime`、`.pythons`、venv、wheelhouse、权重、缓存、账号或密钥。
- 精确 Python 全新直连安装 9.592 秒通过；默认代理路径失败记录保留；`.temp` 过滤、非精确版本拒绝与已有解释器发现通过。
- README 快速开始分段命令在隔离副本通过；真实 GitHub URL 与网盘链接仍需用户填写，远程 clone 验收 W6.9 未执行。
- 云端采证指南已改为初学者版（Windows/实验室/ECS、root/普通用户、可直接复制命令、预期输出、排错）；未连接或修改 ECS。
- 许可证疑点保留并列入 `docs/user_remaining_actions.md`/`docs/third_party_licenses.md`；未上传、未替换模型、未删除本地成果。
