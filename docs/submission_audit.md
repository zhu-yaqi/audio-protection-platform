# 课程提交审计与评分要求对应表

审计日期：2026-12-26（W6.9 远程 clone 验收完成；W6.3 最终提交同步；用户提供的华为云 W4 证据日期为 2026-12-25）。审计基准：本发布目录 `audio-protection-platform/`、原工作区 `APC/`、`WavMark/`、`deployment/` 及已有实验/测试记录。发布目录只做白名单复制、脱敏、精简与补充发布脚本；未修改 APC/WavMark 原始算法、未重训；原工作区历史未删除，但发布目录是白名单子集，未包含全部研究历史。GitHub Public 仓库 <https://github.com/zhu-yaqi/audio-protection-platform> 已由用户创建并完成首次 push；W6.9 已于 2026-12-26 从远程 commit `de79bd542ac3b44c3e9d319b64d36dc4b35a8523` 真实 clone 验收通过（见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md)）；本次验收记录 commit 尚待用户 push。用户已确认 ECS 购买/SSH 登录，并提供了 W4 在 ECS 上真实安装、SSH 隧道访问和算法运行结果；用户说明真实截图已在另一图像输入 ChatGPT 中查看，但本工作区未收到文件、未独立视觉复核。本工作区未连接/修改 ECS，未执行 GitHub push。W6 发布版本地验收、W6.9 远程 clone 验收与 W4 云端证据分别记录。

## 1. 七项评分要求逐项完成度

| 评分项 | 状态 | 已实现功能 / 真实代码路径 | 真实证据 | 当前不足 | 影响助教运行？ |
|---|---|---|---|---|---|
| 1. 接入系统前端（10） | **已完成（自动 DOM 与抽样视觉通过）** | `deployment/frontend/` 原生四页面；上传/播放/下载/Canvas 波形频谱/案例页；FastAPI 路由 `deployment/api/app.py` | W6.1 `docs/images/w6-final/` 16 张截图，DOM 16/16 PASS（68 秒）；W6.9 从真实远程 clone 再次执行 Firefox DOM 16/16 PASS（83.32 秒），50 张截图、2 个真实浏览器下载，抽样视觉检查 6 张正常；HTTP smoke 通过 | 未对全部截图逐张做视觉 gate；W6.1 历史 `visual_gate=INCOMPLETE` 保留；真实浏览器依赖本机 Firefox/geckodriver | API 可运行；真实 GUI 自动验收通过 |
| 2. 论文核心保护功能与 I/O 流程（45） | 已完成 | APC `apcaw.sign/verify` 适配与 PCM16 闭环：`deployment/services/apc_worker.py`；WavMark 加载/长音频/解码：`deployment/services/wavmark_worker.py`、`WavMark/src/` | `results/deployment/pytest-junit.xml`（前序 19 passed 记录）；W6 `smoke_test.sh` 实际 APC 成功/失败、Official/CV 编解码；`docs/case_analysis.md` | WavMark Web 解码为有界偏移搜索而非完整离线 BFD；无批量任务/进度推送 | 否 |
| 3. 论文核心方法正确复现（25） | 基本完成（边界明确） | APC 官方上游原样保留；WavMark 上游 + CV 模型结构/训练流程代码；实验表与协议文档 | APC Table 1/2/8、负控制 CSV（`results/apc/tables/`）；WavMark Protocol A/B/E03 CSV/JSON（`results/wavmark/`）；`docs/experiment_results.md` | WavMark-CV 是 Common Voice-only 课程基线，非论文四数据集 exact replication；E03 Official 溯源缺口；本地 APC PCM16 量化边界有额外失败 | 否 |
| 4. 实验结果验证（10） | 基本完成（未重跑全部研究实验） | 真实聚合 CSV/JSON、图与来源 SHA256；`deployment/config/cases_data.json` 登记；本地平台真实 API 验收 | WavMark Protocol B n=1,600 hosts、Protocol A 嵌套、E03 n=80；APC 1,905 clips 主实验与 85,725 负控制；Pytest/浏览器/HTTP 证据 | 发布包不含原始训练数据和完整历史 runs；本轮 W6 未重新训练或重跑论文实验；只验证发布包安装/平台链路 | 否，但助教无法仅靠发布包重跑 1,905-clip 实验 |
| 5. 案例可视化与结果分析（10） | 已完成 | `deployment/config/cases_data.json`、`deployment/frontend/` 案例页、`results/apc` 与 `results/wavmark` 图表 | 8 张真实案例图在前端与 `docs/images/10–12`；`docs/case_analysis.md` 9 个案例含输入/参数/输出/指标/分析 | 案例为历史只读快照；E03 仅描述性；图表不可在前端重算 | 否 |
| 6. 华为云平台部署（10） | **W4 云端真实运行（用户提供，外部查看截图）；W6 本地验收与 W6.9 远程 clone 通过** | 三套独立环境锁与 CPU 方案、`deployment/scripts/cloud_*.py`、`deployment/config/app.{tunnel,website}.example.json`、systemd/Nginx 模板 | 用户确认北京四 ECS（4 vCPU/8 GiB/80 GiB SSD、Ubuntu 22.04.5、运行中）已购并 SSH 登录成功，且提供 W4 实际部署目录/普通用户 `audioapp`/三套 venv/Python 3.11.9+3.10.22/仅回环 8000/SSH 隧道 18000/health ok；W4 云端 APC 成功与 `RS_DECODE_FAILED`、Official BER 0%/PESQ 4.643、CV BER 46.88%/low confidence、案例 15,180/15,240 均有用户文字/截图记录（见 `docs/cloud_w4_acceptance_report.md`）；W6.9 已验证真实远程 clone 与全新安装/运行 | 用户说明真实截图已在另一图像输入 ChatGPT 中查看，但本工作区未收到文件、未独立视觉复核/归档；CPU PyTorch 版本待终端截图；W6 未在 ECS 部署；域名/备案/TLS/Nginx/公开 HTTP 未采用或未核实；systemd 仅见 `ces-uniagent.service`，未配置应用自启；W4 云端结果不能替代 W6 或 W6.9 | 本地可运行；W4 云端演示有用户提供证据；W6.9 远程 clone 通过；W6 未在 ECS 部署 |
| 7. README 与文档（5） | **完成（W6.9 验收记录 commit 待 push）** | 根 [README.md](../README.md)，`docs/` 安装/架构/实验/案例/许可/云/发布指南/Public 审计/W6.9 验收报告 | 快速开始与真实 GitHub clone URL、CPU smoke 证据、W4 云端结果与 W4/W6 差异分析、权重网盘链接/提取码、Public 发布审计、W6.9 实际远程 clone 验收报告与 JSON | W4 云端截图未在本地归档/独立视觉复核；Python wrapper 默认代理路径失败记录保留；W6.9 抽样视觉非逐张，网盘下载未由 Agent 验证；验收记录 commit 待用户 push | HTTP smoke 可运行；公开审计完成；远程 clone 通过；仅需 push 记录并提交课程平台 |

## 2. 实际文件与证据位置

- 发布目录：`audio-protection-platform/`（与原始 `APC/`、`WavMark/`、`deployment/` 隔离）。
- 权重包：`audio-protection-weights-v1.0.zip`（工作区根目录，SHA256 `0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`）。
- 核心源码：`APC/upstream/apcaw-python/`；`WavMark/upstream/wavmark/`、`WavMark/src/`；`deployment/api/`、`services/`、`frontend/`。
- 依赖与安装：`deployment/requirements/cloud-{gateway,apc,wavmark}.lock.txt`、`scripts/setup_cpu.sh`、`scripts/install_weights.py`、`scripts/prepare_wheelhouse.sh`。
- 结果与图表：`results/apc/`、`results/wavmark/`、`docs/images/`。
- 本次隔离验收：`docs/clean_install_test_report.md`、`results/deployment/clean_install_smoke.json`、`results/deployment/one_second_smoke.txt`、`results/deployment/w61_http_smoke.json`；W6 隔离副本中真实 HTTP smoke 37.39 s 全部通过，W6.1 GUI 后复跑 34.468 s 全部通过（前次 38.185 s）；APC 成功/失败、Official/CV BER 0.0%/Exact=true、teacher 权限、重启/停止均实测。
- W6.9 远程 clone 验收：`docs/remote_clone_acceptance_report.md`、`results/deployment/w69_remote_clone_acceptance.json`；2026-12-26 从远程 commit `de79bd542ac3b44c3e9d319b64d36dc4b35a8523` 真实 clone 后完成精确 Python、权重、联网新环境、`check_env.sh`、真实 HTTP smoke、Firefox GUI、下载与停止清理；结论 PASS。
- W4 云端真实运行证据：`docs/cloud_w4_acceptance_report.md`、`results/deployment/cloud_w4_acceptance_summary.json`、`docs/images/cloud-w4/README.md`（本工作区截图文件 0 张；用户说明另一 ChatGPT 已查看）；与 W6.1/W6.9 本地结果分开记录，不混用。
- Public 发布审计：`docs/public_release_audit.md`；GitHub 仓库 <https://github.com/zhu-yaqi/audio-protection-platform>；W6.9 远程 clone 验收已执行通过，见 `docs/remote_clone_acceptance_report.md`。

## 3. 本次发布变更边界

- 不修改 `APC/upstream/apcaw-python/src/apcaw/` 与 `WavMark/upstream/wavmark/src/wavmark/` 算法源码。
- 不修改原研究目录的模型权重；权重包仅按字节复制并记录 SHA256。
- 不把训练数据、历史 checkpoint、`results/` 全量、`.conda`/`.venv`、缓存、日志、真实账号/密钥放入发布目录。
- 演示音频采用可公开再分发的 LibriSpeech CC BY 4.0 音频；16 kHz 示例为明确记录的派生文件。W4 云端实际使用旧 bundle 的 CC0 合成示例，已在 W4/W6 差异报告中明确区分，不把两者当作同一输入。
- 前端登录页提示、示例标签与 `cases_data.json` 的来源/样例元数据更新到本发布流程；历史实验数值和图表数据不改。
- 发布脚本增加精确 Python/wheelhouse 初始化、权重安装校验、真实 HTTP smoke 与安全启停入口；原 `deployment/scripts/cloud_*` 校验门槛未放宽。
- W6.2 仅同步用户提供的云端证据、网盘链接和发布文档；未修改算法、权重、阈值、模型或现有 ECS 服务，未新增功能。
- W6.3 仅完成 GitHub Public 仓库 URL 替换、公开审计、`.gitignore` 完善、清单重建与本地首次 commit；未修改算法、权重、实验结果或 ECS，未 push。
- W6.9 仅新增验收报告/JSON、同步文档状态并重建清单，形成本地记录 commit；未修改运行代码、算法、权重、阈值、历史结果或 ECS，未执行 GitHub push。

## 4. 许可证与再分发审计

- APC 上游：BSD-2-Clause；WavMark 上游：MIT（上游 LICENSE 文本保留原样）。
- 模型权重：Official 记录来自上游发布权重/模型卡（MIT 记录）；WavMark-CV 无单独许可文件，公开上传前需确认课程/作者授权。用户已创建并填写百度网盘分享，但本 Agent 未下载验证分享内容，分享存在不等于授权已确认。
- LibriSpeech 音频：CC BY 4.0，保留 `assets/audio/LibriSpeech_ATTRIBUTION.txt` 与衍生修改说明；W4 云端合成音为独立 CC0 演示，不混入 W6 音频来源说明。
- 已逐项检查 68 个 wheel（63 个包），见 `results/deployment/wheel_license_inventory.csv`；PESQ 受限实现暂缓再分发，7 个 native wheel 需补源码/许可证义务、3 个需继续核对 bundled components。不要把包元数据 MIT 当成整包授权。
- 不添加未经授权的第三方许可证；项目自写代码未新增统一 LICENSE，公开开源前由作者明确选择。

## 5. 发布目录安全审计

- 发布目录不含 `.runtime/`、`.venv/`、`.conda/`、`.pythons/`、`.wheelhouse/`、权重 blob、SSH 私钥、真实密码/Token、原始训练数据或实验室绝对路径。
- `.gitignore` 已覆盖模型权重/权重 ZIP、wheelhouse、运行时目录、venv/Conda、缓存、日志、私钥/证书、`.env`、账号凭据、训练数据集目录和临时文件；实际提交前仍检查暂存清单。
- W6.3 已执行文件哈希、JSON/链接、PNG 元数据、敏感模式与绝对路径扫描；W6.9 追加验收记录后再次执行静态/敏感扫描，结果见 [public_release_audit.md](public_release_audit.md) 和 [final_release_audit.md](final_release_audit.md)；不声称任意编码下绝对无秘密。
