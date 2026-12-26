# 华为云部署状态与可部署准备

## 1. 当前真实状态与证据边界

**用户确认/提供的云端环境：**华为云 ECS 已购买并成功 SSH 登录；北京四区域、实例名 `audio-protection-ecs`、4 vCPU / 8 GiB RAM / 80 GiB SSD、Ubuntu 22.04.5 LTS、运行中；EIP 与 SSH 密钥已配置，购买费用 387 元由代金券抵扣。用户还提供了实际部署信息：普通服务用户 `audioapp`、部署目录 `/opt/audio-platform/release`、Python 3.11.9 与 3.10.22、三套虚拟环境（`deployment/.venv`、`APC/.venv`、`WavMark/.venv`）、历史失败环境 `WavMark/.venv.failed-20261221_151651`（保留未处理）、服务仅监听 `127.0.0.1:8000`、Windows 通过 SSH 本地端口转发访问 `127.0.0.1:18000`、健康检查 `status=ok`/`service=unified-audio-content-protection`、系统识别内存 7.4 GiB、检查时可用 6.7 GiB、根分区剩余 66 GiB。以上均为用户提供信息，助手本轮未连接 ECS 独立复核。

**W4 云端真实运行证据（2026-12-25，用户提供截图文字记录）：**ECS 上实际安装并运行的是 **W4 版本**。用户已通过 SSH 隧道打开平台并运行 APC、WavMark 和案例页面；关键结果如下，完整记录与差异分析见 [cloud_w4_acceptance_report.md](cloud_w4_acceptance_report.md) 和 [cloud_w4_acceptance_summary.json](../results/deployment/cloud_w4_acceptance_summary.json)。

| 项目 | W4 云端真实结果（用户提供） |
|---|---|
| APC 签名 / 正确验证 | 299 ms / 212 ms；`verified=true`，提取 `APC 课程演示：内容签名 2026` 并通过 Ed25519 验签 |
| APC 错误验证 | 1.76 s；`verified=false`、`error_type=RS_DECODE_FAILED`（不是 `SIGNATURE_INVALID`） |
| Official WavMark（8.02 s） | 6.92 s；BER 0.00%（0/32）、Exact 100%、SNR 33.95 dB、PESQ 4.643（PESQ-WB raw MOS） |
| WavMark-CV step 69350（8.02 s） | 17.48 s；BER 46.88%（15/32）、Exact 0%、SNR 35.40 dB、PESQ 4.637、pattern 相似度 0.50 < 阈值 0.80，闭环恢复失败（失败证据保留） |
| 真实案例页面 | 可打开；APC Phase 4 主实验 15,240 案例、verified 15,180/15,240、Identity 1,902/1,905（99.84%）、`CONDITIONAL_PASS`；E03 Official 来源链缺口保留 |

**截图证据限制：**用户说明上述结果来自真实截图，并说明真实截图已在另一个支持图像输入的 ChatGPT 对话中提供并查看；但当前工作区**没有收到截图图片文件**，本工作区未进行独立视觉复核、OCR 或截图哈希核验。预期截图归档目录见 [docs/images/cloud-w4/README.md](images/cloud-w4/README.md)；如后续需要把截图纳入仓库作为补充证据，收到脱敏文件后再更新摘要并复核，不要求重新部署。云端 CPU PyTorch 实际版本仍待终端截图确认（W4/W6 锁文件均要求 `torch==2.5.1+cpu`）。

**访问方式与未采用/未核实项：**当前通过 SSH 本地端口转发访问，不是公开域名网站。课程老师明确说明本次课程验收不要求处理备案，当前未办理备案；域名、TLS、公开 HTTP 访问未采用；Nginx 状态未核实；systemd 查询仅显示 `ces-uniagent.service`（华为云监控 Agent），未发现匹配的应用服务，因此不得宣称已配置应用开机自启动。

**W4/W6 区分：**W4 已在 ECS 实际运行；W6 发布版仍只在本机 Ubuntu 22.04 CPU 隔离环境验收（含 W6.9 于 2026-12-26 从真实 GitHub 远程 clone 验收通过，见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md)），**尚未部署到 ECS**。W4 云端单次结果不能替代 W6 本机验收或远程 clone 验收；W6.1 本机结果保持不变。W4 与 W6 的演示音频不同（W4 bundle 为 CC0 合成音，W6 为 LibriSpeech CC BY 4.0 衍生音），而 WavMark worker、权重配置、阈值、长音频协议和 PESQ 实现一致；云端 CV 失败原因与未确定项见 [cloud_w4_acceptance_report.md](cloud_w4_acceptance_report.md)。**不需要为了版本号一致在 ECS 重新部署 W6，也不要修改现有 W4 服务。**

已验证的本机路径：

- 本机 Ubuntu 22.04 x86_64 CPU 安装与真实 API 验收：见 [clean_install_test_report.md](clean_install_test_report.md)。
- 三套独立环境锁与离线 wheelhouse：`deployment/requirements/cloud-{gateway,apc,wavmark}.lock.txt`。
- 配置模板：`deployment/config/app.tunnel.example.json`（SSH 隧道模式）与 `app.website.example.json`（HTTPS 反代模式）。
- 服务模板：`deployment/deploy/systemd/`、`deployment/deploy/nginx/`；模板存在不代表 ECS 上已配置或启用。

## 2. 云端补证与截图归档（只读）

W4 已实际部署运行，不需要重新部署；W6 不要求上云。以下为可选补充或仍需确认的材料，不阻塞本次课程提交：

1. 如后续需要把云端截图纳入仓库作为补充证据，按 [docs/images/cloud-w4/README.md](images/cloud-w4/README.md) 脱敏归档（遮盖公网/内网 IP、实例 ID、云账号标识、登录来源 IP、密钥路径等）。当前工作区 0 张；用户说明真实截图已在另一支持图像输入的 ChatGPT 对话中查看，本工作区未独立视觉复核或归档。
2. 如有 CPU PyTorch 版本截图（如 `12_cpu_torch.png`）或 `13_service_status.png`，可补充确认；没有也不影响已记录的 W4 结果。
3. 用户自行确认权重网盘分享可下载、文件 SHA256 与 README 一致以及再分发授权；助手不代替用户登录账号下载或上传。
4. 如需补采只读状态，按 [cloud_evidence_collection_guide.md](cloud_evidence_collection_guide.md) 的初学者版步骤，区分 Windows 本地 PowerShell、实验室 Ubuntu 终端、ECS SSH 终端和网页控制台，以及 root/普通服务用户。采集时不得安装、重启、改配置、开放端口或上传文件；指南不要求运行 smoke 或重新部署。
5. 不安排 W6 在 ECS 重部署；W6 仅本地隔离验收（含 W6.9 远程 clone 通过），W4 云端证据保持原样，不得用本机 W6.1/W6.9 结果或 W4 云端结果互相代替。

域名/备案/TLS、Nginx 与 systemd 必须按实际方式记录为“已验证”“未采用”或“未核实”，不得从模板文件存在推断实际部署。不得将密码、私钥、Token、Session Secret 或完整私有配置放进证据包。

## 3. 两种访问模式

| 模式 | 用途 | 监听与 Cookie | 启用条件 |
|---|---|---|---|
| A：SSH 隧道（`tunnel`） | 不开放公网 Web 端口的最小演示 | FastAPI 仅 `127.0.0.1:8000`；Cookie `Secure=false` | 通过 SSH 本地转发访问；安全组不开放 80/443 |
| B：HTTPS 网站（`website`） | 面向授权的公网/内网网站访问 | Gateway 仍仅 `127.0.0.1`，由 Nginx 反代；Cookie `Secure=true` | 需满足备案/地域、域名、TLS、安全组、Nginx/systemd 审核等前置条件 |

两种模式都关闭 `/api/docs`，单 Uvicorn worker，HTTP 请求体、上传大小、时长、并发和超时限制保持开启；WavMark 并发 1，线程按 2/4 核配置生成。不要在未配置 HTTPS 时关闭 `cookie_secure` 来“修复”登录。当前 W4 云端使用模式 A。

## 4. 目标云主机建议（规划，不是实测）

| 项目 | 建议 |
|---|---|
| 系统 | Ubuntu 22.04 LTS x86_64，仅 CPU |
| 推荐规格 | 4 vCPU / 8 GiB；兼容 2 vCPU / 8 GiB，演示尽量串行 |
| 磁盘 | 60–80 GiB（系统 10–20，CPython/环境 2–4，wheelhouse/构建 3–8，runtime 5+，余量） |
| Python | Gateway/APC 3.11.9；WavMark 3.10.22（独立环境） |
| 并发/线程 | 4 核：APC 2 线程、WavMark 4 线程、各并发 1；2 核：APC 1、WavMark 2、各并发 1 |
| 内存保护 | 模板 `MemoryHigh=4G`、`MemoryMax=5G`；需在目标机用真实音频调优 |
| 公网端口 | 隧道模式不开放 Web 端口；网站模式才由管理员配置 443 |

以上不是云端性能实测；现有云端证据是 W4 单次功能演示，不构成 SLA、并发或长稳结论。2 vCPU 上 30 秒音频及偏移搜索可能接近 180 秒 worker 超时。公开前必须在目标实例实测 1 秒、8 秒、30 秒、低置信解码、并发排队和磁盘/内存。

## 5. 未来如需部署 W6 的顺序（需后续明确授权）

现有 ECS 上的 W4 部署保持不动。只有用户另行明确授权版本升级/重部署范围、访问、预算与数据保留方案时，才执行以下流程：

1. 确认区域、预算、备案与网络政策；不把本机实验室速度当云性能。
2. 评估是否复用现有普通服务用户 `audioapp`、`/opt/audio-platform/release` 与三套 venv；不要使用 root 运行网关，不删除历史失败环境或已有数据。
3. 传输 W6 发布目录（不含 `.runtime`、`.venv`、`.pythons`、`.wheelhouse` 或秘密）和 `audio-protection-weights-v1.0.zip`；核验权重包 SHA256。
4. 按 `docs/cpu_install.md` 安装独立精确 CPython、准备/验证 wheelhouse、执行 `setup_cpu.sh`（可带 `--offline`）。不要把实验室 `.conda` 复制到云主机。
5. 选择 `tunnel` 或 `website` 模式配置；`cloud_validate.py` 必须通过。
6. 运行 `cloud_init.py` 生成新账号、APC 密钥和 session secret；只把密码通过安全渠道交付老师。
7. 选择进程管理：Systemd 使用 `deployment/deploy/systemd/unified-platform.service.example` 的 `serve` 路径；或者在有 pidfd 的控制 Python 下使用 `start.sh`/`stop.sh`。不要同时启动两种机制占用同一端口。
8. 先验收回环健康、登录、APC、WavMark Official/CV、下载、案例、teacher、重启与日志脱敏；停止测试服务后再决定是否保留正式服务。
9. 网站模式：另行审核 TLS 证书、Nginx 配置（Ubuntu 22.04 使用 `listen 443 ssl http2;`）、`nginx -t`、systemd 单元、备案/域名和防火墙；不要把 `127.0.0.1:8000` 直接暴露公网。
10. 记录云端部署的实际版本（W4 或 W6），不能混用；本发布不要求重新部署。

## 6. 安全与限制

- 演示阶段只有 `admin`/`teacher` 两个角色，权限相同；没有注册、数据库审计、细粒度 artifact ACL 或多租户隔离。
- 会话 Cookie 为无状态 HMAC；修改密码不会自动撤销旧 token，若需撤销应同时轮换 `session_secret`。
- 重启后可用 `scripts/start.sh` 检查服务；停止用 `scripts/stop.sh`，不会按端口或进程名杀服务。
- 云主机细节（镜像、防火墙、systemd、Nginx、备份与证书）在未获授权前不应实际操作。
- 用户提供的权重网盘分享不改变再分发授权待确认状态；wheelhouse 继续暂缓公开上传。
