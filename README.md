# APC + WavMark 统一音频内容保护平台

课程项目最终发布版本（W6）。本项目把两种音频内容保护方法集成到同一套可操作、可验证的本地 Web 平台：

- **APC**：Asymmetric Phase Coding 音频水印，使用官方 `apcaw` Python 实现完成签名与验证。
- **WavMark**：神经网络音频水印，支持 Official WavMark 与课程自训的 WavMark-CV Final（step 69350）两个模型。

本机 Ubuntu 22.04 x86_64 CPU 安装与 API 验收已完成。用户已提供 2026-12-25 华为云 ECS 上 **W4 版本**真实安装、SSH 隧道访问与算法运行结果的文字/截图记录；用户说明真实截图已在另一个支持图像输入的 ChatGPT 对话中提供并查看，但本工作区尚未收到截图文件，因此未独立视觉复核或归档。**W6.9 真实远程 GitHub clone 验收已于 2026-12-26 通过**（见 [docs/remote_clone_acceptance_report.md](docs/remote_clone_acceptance_report.md)）；**W6 发布版仍只在本机隔离环境验收，尚未部署到 ECS**。云端状态、W4 实际结果及 W4/W6 差异见 [docs/cloud_deployment.md](docs/cloud_deployment.md)、[docs/cloud_w4_acceptance_report.md](docs/cloud_w4_acceptance_report.md) 和 [docs/cloud_evidence_collection_guide.md](docs/cloud_evidence_collection_guide.md)。

## 助教快速开始（先看这里）

### 运行要求

- Ubuntu 22.04 LTS、x86_64、CPU；推荐 4 vCPU / 8 GiB RAM，至少 8 GiB 可用磁盘。
- 需要管理员预先安装系统构建/音频依赖及 Git、unzip（解包离线制品）（见 [docs/cpu_install.md](docs/cpu_install.md)）；项目脚本不会执行 sudo/apt。
- Gateway/APC 必须使用精确 Python **3.11.9**，WavMark 必须使用精确 Python **3.10.22**。安装脚本不会替换系统 Python，也不会放宽版本检查。
- GitHub 仓库已由用户创建为 Public：<https://github.com/zhu-yaqi/audio-protection-platform>；权重网盘链接/提取码已按用户提供的信息填入下方，但本 Agent 未联网验证分享可用性、文件内容或再分发授权；可选 wheelhouse 继续暂缓公开，GitHub 仓库中不含权重或 wheelhouse。

### 联网安装（完整流程）

1. 从 GitHub 仓库 clone 项目；从下方用户提供的课程网盘分享下载权重 zip。网络安装路线还需要可访问的 PyPI 与 PyTorch CPU wheel 索引。
2. 安装用户态 `uv`（按其官方安装文档），然后在仓库根目录执行：

```bash
git clone https://github.com/zhu-yaqi/audio-protection-platform.git audio-protection-platform
cd audio-protection-platform
bash scripts/install_python.sh
bash scripts/install_weights.sh /absolute/path/audio-protection-weights-v1.0.zip
bash scripts/setup_cpu.sh
bash scripts/check_env.sh
bash scripts/start.sh
```

> 仓库地址：<https://github.com/zhu-yaqi/audio-protection-platform>（Public）。W6.3 首次 push 与 W6.9 真实远程 clone 验收已完成（2026-12-26，验收 commit `de79bd542ac3b44c3e9d319b64d36dc4b35a8523`）；W6.9 只追加验收报告/文档与清单，该记录 commit 需用户后续 push。W6.9 使用文档列出的国内镜像完成联网环境安装；详见验收报告。

3. 在另一个终端运行真实 HTTP smoke test：

```bash
bash scripts/smoke_test.sh
```

4. 浏览器打开 <http://127.0.0.1:8000/>。首次初始化生成的账号凭据只写入本机 `deployment/.runtime/local_credentials.txt`（权限 0600），请在本机私密查看，不要粘贴到聊天、报告或截图。用 `admin` 登录后分别验证 APC 签名/验证和 WavMark Official/CV；完成页面操作。查看运行状态可用 `bash scripts/status.sh`。

5. 完成后停止本轮启动的服务：

```bash
bash scripts/stop.sh
```

`setup_cpu.sh` 在缺少 wheelhouse 时在线下载/构建锁定依赖并创建三套独立 venv；首次下载时间取决于网络。权重包 SHA256、wheelhouse 可选制品和完整命令见下方“模型权重下载与校验”和 [docs/cpu_install.md](docs/cpu_install.md)。

### 离线安装（完整流程）

离线流程仍需外部预先提供 Linux x86_64 可用的精确 CPython 3.11.9/3.10.22、系统依赖、权重 zip 和解压后的 wheelhouse。当前 wheelhouse **不包含 CPython**；本仓库没有发布可离线安装的 Python 解释器制品。不能把在线 Python 安装成功等同于离线 Python 已准备好。

```bash
# 仓库源码须已从发布者取得；离线机器不运行 git clone 或 install_python.sh
cd /absolute/path/audio-protection-platform
ARTIFACT_DIR=/absolute/path/downloads
printf '%s  %s\n' \
  0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883 \
  "$ARTIFACT_DIR/audio-protection-weights-v1.0.zip" | sha256sum --check
printf '%s  %s\n' \
  8312cb159aad4fa51fd2c23ed007846a7d97a16591bc894138a51e61df7ff15e \
  "$ARTIFACT_DIR/audio-protection-wheelhouse-cp310-cp311-linux-x86_64-v1.0.zip" | sha256sum --check
# 仅在已获准使用/再分发该依赖包时解包到全新目录
WHEELHOUSE_PARENT="$(mktemp -d "$PWD/../audio-protection-offline-deps.XXXXXX")"
unzip -q \
  "$ARTIFACT_DIR/audio-protection-wheelhouse-cp310-cp311-linux-x86_64-v1.0.zip" \
  -d "$WHEELHOUSE_PARENT"
# 使用可信来源预置的两个精确解释器绝对路径
bash scripts/install_weights.sh "$ARTIFACT_DIR/audio-protection-weights-v1.0.zip"
bash scripts/install_weights.sh --check-installed
bash scripts/setup_cpu.sh --offline \
  --py311 /absolute/path/cpython-3.11.9/bin/python3.11 \
  --py310 /absolute/path/cpython-3.10.22/bin/python3.10 \
  --wheelhouse "$WHEELHOUSE_PARENT/wheelhouse" --cores 4 --port 8000
bash scripts/check_env.sh
bash scripts/start.sh
```

另一个终端执行 `bash scripts/smoke_test.sh`，结束后执行 `bash scripts/stop.sh`。不要将未验证的解释器压缩包或系统 Python 路径当成可用离线制品。若只缺一个解释器，优先同时为 `--py311` 和 `--py310` 提供两个已验证绝对路径。

### 下载与完整性（权重分享由用户提供；下载内容与授权待确认）

权重文件名为 `audio-protection-weights-v1.0.zip`，大小 41,359,714 bytes，SHA256：
`0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`。

- 分享名称：语音识别与合成课程项目
- 用户提供的百度网盘权重链接：<https://pan.baidu.com/s/1-XOje6VJlMRLl1NFjgzT2g>；提取码：`1234`。
  链接/提取码由用户创建并提供，本 Agent 未联网下载验证分享可用性、文件内容或再分发授权。
- 可选 wheelhouse（**含 PESQ，公开再分发暂缓，需完成许可核查**）：`audio-protection-wheelhouse-cp310-cp311-linux-x86_64-v1.0.zip`，382,163,812 bytes，SHA256：`8312cb159aad4fa51fd2c23ed007846a7d97a16591bc894138a51e61df7ff15e`。该制品仅为可选离线依赖包，不含 Python；**本轮未提供公开下载链接**，不要编造链接。
- 如本机已有两个精确解释器，可跳过 `install_python.sh` 并用 `--py311` / `--py310` 显式传给 `setup_cpu.sh`。

### 权限模型与首次登录

`admin` 和 `teacher` 是两个初始化账号标签，当前 API 和前端功能权限相同；没有细粒度 RBAC、账户管理、审计数据库或多租户隔离。需要有效登录态的 API/产物对任一账号开放，产物没有按创建者隔离。公开路由包括登录资源与 health；细节见 [permissions_audit.md](docs/permissions_audit.md)。

---

## 1. 运行环境与硬件要求

- 已验证目标：**Ubuntu 22.04 LTS x86_64，仅 CPU**（本次在 Ubuntu 22.04.5 验证）。
- Python：使用独立精确版本 **3.11.9**（Gateway、APC）和 **3.10.22**（WavMark）；脚本拒绝近似版本。
- 硬件：最低 2 vCPU / 8 GiB RAM；推荐 4 vCPU / 8 GiB RAM；至少 8 GiB 可用磁盘（含 wheelhouse/环境/结果）。
- 无需 GPU、无需重新训练、无需华为云账号。
- 原生 Windows 未验证；不要把本仓库说成支持 Windows 原生运行。WSL2 也未在本轮验收。
- 系统前置依赖见 [docs/cpu_install.md](docs/cpu_install.md)（编译器、`libsndfile1` 等，需管理员手动安装，脚本不会 sudo/apt）。

## 2. 模型权重下载与校验

权重不放入 GitHub。请从课程云盘下载（以下分享由用户创建并提供，尚未由 Agent 验证下载内容与授权）：

- **分享名称**：语音识别与合成课程项目
- **百度网盘下载链接**：<https://pan.baidu.com/s/1-XOje6VJlMRLl1NFjgzT2g>
- **提取码**：`1234`
- 文件名：`audio-protection-weights-v1.0.zip`
- 压缩包大小：**41,359,714 bytes**（约 39.44 MiB）
- 压缩包 SHA256：`0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`

压缩包内只包含两个模型权重、`README.txt`、`SHA256SUMS.txt`、`weights_manifest.json`，不含 APC 私钥、密码、Token 或环境：

| 模型 | 包内路径 | 安装目标 | 大小 / SHA256 |
|---|---|---|---|
| Official WavMark | `official/step59000_snr39.99_pesq4.35_BERP_none0.30_mean1.81_std1.81.model.pkl` | `WavMark/checkpoints/step59000_...model.pkl` | 10,019,039 B / `7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144` |
| WavMark-CV Final (step 69350) | `wavmark_cv/wavmark_cv_step_069350.pt` | `WavMark/checkpoints/wavmark_cv_step_069350.pt` | 34,912,130 B / `6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249` |

下载后先检查：

```bash
sha256sum audio-protection-weights-v1.0.zip
# 应为 0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883
```

安装到仓库（脚本会拒绝覆盖不一致的已有文件，已有同内容文件视为已安装）：

```bash
bash scripts/install_weights.sh /path/to/audio-protection-weights-v1.0.zip
bash scripts/install_weights.sh --check-installed
```

权重许可与来源说明见 [docs/third_party_licenses.md](docs/third_party_licenses.md)。Official 的原始模型卡授权快照仍待补（现有仅二级记录），CV 需作者/课程负责人授权；用户已自行创建网盘分享，但再分发授权与分享文件内容仍需确认，本 Agent 未上传或验证分享文件，确认前不要进一步公开传播。

### 2.1 可选离线 wheelhouse（推荐网络受限时使用）

**许可阻塞：该 ZIP 含 PESQ 受限实现及需补合规材料的 native libraries，授权确认前不要公开上传。** 本项目已实际构建并验证过一个离线 wheelhouse（68 个 wheel，解压约 372 MiB，含 CPU PyTorch、PESQ、本地 `apcaw`/`wavmark` wheel），只有在许可/源码义务确认且发布者决定提供时，才可上传到云盘作为备用制品：

- **本轮不提供公开下载链接**：授权确认前暂缓公开上传，不要编造 URL。
- 文件名：`audio-protection-wheelhouse-cp310-cp311-linux-x86_64-v1.0.zip`
- 大小：**382,163,812 bytes**
- SHA256：`8312cb159aad4fa51fd2c23ed007846a7d97a16591bc894138a51e61df7ff15e`

解压后得到 `wheelhouse/` 目录（含 `SHA256SUMS`、`wheelhouse_manifest.json`、`.complete`）。仍需准备精确 Python 3.11.9 / 3.10.22（可用 `scripts/install_python.sh` 或管理员预置），然后：

```bash
bash scripts/setup_cpu.sh --offline --wheelhouse /path/to/wheelhouse
```

`setup_cpu.sh` 会自动验证 wheelhouse 清单并离线安装；不提供该项时默认联网生成。

## 3. 从 git clone 开始的安装命令

> 仓库地址：<https://github.com/zhu-yaqi/audio-protection-platform>（Public）。以下命令已由 2026-12-26 W6.9 真实远程 clone 验收实际执行通过；详见 [docs/remote_clone_acceptance_report.md](docs/remote_clone_acceptance_report.md)。

```bash
git clone https://github.com/zhu-yaqi/audio-protection-platform.git audio-protection-platform
cd audio-protection-platform

# 1. 管理员按 docs/cpu_install.md 安装系统编译/音频依赖（此处不自动 sudo）
# 2. 准备精确 CPython 3.11.9 / 3.10.22
#    推荐：先在用户态安装 uv（见 https://docs.astral.sh/uv/ ），然后：
bash scripts/install_python.sh
#    或者把已有精确解释器路径作为 setup_cpu.sh 的 --py311/--py310 传入

# 3. 下载并校验/安装模型权重（需先完成“模型权重下载与校验”中的下载）
bash scripts/install_weights.sh /path/to/audio-protection-weights-v1.0.zip

# 4. 创建三套独立环境、生成配置、严格校验并初始化账号/密钥
bash scripts/setup_cpu.sh

# 5. 检查环境
bash scripts/check_env.sh

# 6. 启动（仅回环 127.0.0.1:8000）
bash scripts/start.sh

# 7. 在另一个终端执行真实 HTTP 冒烟
bash scripts/smoke_test.sh

# 8. 停止
bash scripts/stop.sh
```

说明：

- `setup_cpu.sh` 首次运行会调用 `prepare_wheelhouse.sh`，联网下载/构建 CPU 依赖（PyPI、PyTorch CPU 索引、PESQ 源码构建）。国内网络可设置 [docs/cpu_install.md](docs/cpu_install.md) 中的镜像环境变量。
- 若已获授权并准备好离线 wheelhouse（或解包了获准分发的可选压缩包），可运行 `bash scripts/setup_cpu.sh --wheelhouse /path/to/wheelhouse --offline`。
- 如果未安装 `uv`，`install_python.sh` 会给出明确错误；也可使用 `python3 deployment/scripts/cloud_python_plan.py ...` 打印源码构建计划（只打印，不执行）。
- 端口默认 8000；若被占用，在**创建配置前**用 `bash scripts/setup_cpu.sh --port 8001`，或停止服务后归档 `deployment/config/app.cloud.local.json` 再重跑。

## 4. 环境检查、启停与浏览器访问

```bash
bash scripts/check_env.sh      # 校验权重、Python 版本、依赖锁、CPU torch、源码来源、runtime 权限
bash scripts/start.sh          # 后台启动并等待 /api/health
bash scripts/status.sh         # 进程身份 + 回环健康（支持 pidfd 时）
bash scripts/stop.sh           # 只停止本配置管理的进程
bash scripts/start.sh --foreground   # pidfd 不可用时的前台运行模式（Ctrl+C 停止）
```

- 浏览器访问：<http://127.0.0.1:8000/>（只监听回环，不开放公网）。
- 若修改端口，使用对应 `http://127.0.0.1:<port>/`；API 文档 `/api/docs` 在发布配置中关闭。
- 安装和运行日志位于 `deployment/.runtime/`（0700/0600），不要提交或公开。

## 5. 初次登录账号获取

首次 `setup_cpu.sh` 会随机生成 `admin`（管理员）和 `teacher`（老师）两个账号，密码哈希写入 `deployment/.runtime/accounts.json`，明文**只一次**写入：

```bash
less deployment/.runtime/local_credentials.txt
```

该文件权限应为 `0600`。不要把内容贴入 README、截图、日志、聊天或 Git；老师账号密码应通过安全渠道单独交付。新部署不包含任何默认固定密码。

## 6. 自动化测试与真实算法 Smoke Test

发布目录包含无需 pytest/httpx 的端到端测试脚本，直接通过 stdlib HTTP 访问已启动服务：

```bash
bash scripts/check_env.sh
bash scripts/start.sh
bash scripts/smoke_test.sh
# 输出私有 JSON：deployment/.runtime/smoke-reports/smoke-*.json
bash scripts/stop.sh
```

`smoke_test.sh` 会实际执行：健康检查、未登录 401、`/api/docs` 关闭、受保护静态资源拒绝、`admin` 登录、模型状态、APC 公钥、APC 真实签名/下载/验证成功、未签名原音验证失败、Official 与 CV 的真实编码/下载/解码与 BER/Exact、案例接口与图片/音频下载、登出后产物 401、teacher 登录与权限、最终登出。报告只记录脱敏字段。

**W6 本发布实测**（全新隔离目录 + 三套新 CPU 环境，CC BY 4.0 示例音频）：`smoke_test.sh` **37.39 s，全部通过**；APC 签名 0.359 s/验证 0.323 s，未签名原音返回 `SIGNATURE_INVALID`；Official 8.02 s BER **0.0%**/Exact=true（7 段、0 skip、SNR 33.95 dB、PESQ 4.008）；CV 8.02 s BER **0.0%**/Exact=true（6 段、1 skip、SNR 26.65 dB、PESQ 2.320）；1.0 s 样本两模型均 BER 0.0%/Exact=true。详细记录见 [docs/clean_install_test_report.md](docs/clean_install_test_report.md) 与 `results/deployment/clean_install_smoke.json`。

**W6.1 GUI 后回归实测**（同一隔离环境、同步最新脚本后再次启动，完成后已停止服务）：`smoke_test.sh` **34.468 s，status=pass，algorithm_roundtrip_status=exact**；APC 签名 0.386 s、验证 0.314 s，未签名原音 0.925 s 返回 `SIGNATURE_INVALID`；Official 8.02 s 编码/解码 10.562/6.054 s、BER **0.0%**/Exact=true（7 段、0 skip、SNR **33.9458 dB**、PESQ **4.0079**）；CV 8.02 s 编码/解码 9.572/6.251 s、BER **0.0%**/Exact=true（6 段、1 skip、SNR **26.6496 dB**、PESQ **2.3195**）；teacher 登录通过，登出后产物 401。机器可读证据：`results/deployment/w61_http_smoke.json`（此前同条件的 38.185 s 复跑也通过，私有日志保留在 `.validation`，不进入发布清单）。

本发布目录**不包含**原研究用 pytest 测试目录（它们依赖实验室 fixture 与旧研究环境，直接复制会误导）；W1–W6 已有真实测试证据保留在：
- `results/deployment/pytest-junit.xml`（19 项原平台回归/边界测试记录）；
- `results/deployment/browser_acceptance_summary.json`（本轮 DOM 16/16 PASS；visual gate INCOMPLETE）；
- `docs/clean_install_test_report.md`（W6/W6.1 隔离安装与真实 HTTP 验收，记录实际命令、结果、失败/限制）；
- `results/deployment/clean_install_smoke.json`（W6 脱敏 smoke 输出）；
- `results/deployment/w61_http_smoke.json`（W6.1 GUI 后回归 smoke 输出）。

## 7. 课程背景与项目目标

课程评分要求覆盖：接入系统前端、实现论文核心保护功能与输入输出流程、复现论文核心方法、实验结果验证、案例可视化分析、华为云部署、README 文档。本项目对应目标：

1. 不重新实现论文算法，在独立 Python 环境中复用 APC 官方实现与 WavMark 模型加载/推理代码。
2. 提供真正可调用的 REST API 与浏览器页面，支持上传、处理、播放、下载、指标与案例查看。
3. 保留真实实验结果与失败边界，不伪造云端部署、训练记录或测试通过结果。
4. 提供助教可独立安装的 CPU 流程、权重包校验与离线依赖准备脚本。

## 8. 原论文与官方来源

| 方法 | 论文 / 官方代码 | 本项目使用 |
|---|---|---|
| APC | *Asymmetric Phase Coding Audio Watermarking*（ arXiv:2605.07241v3，<https://arxiv.org/abs/2605.07241>）；官方 Python 实现 <https://github.com/GY19A/asymmetric-phase-coding-audio-watermarking> | `APC/upstream/apcaw-python/`（BSD-2-Clause，未修改算法），官方 `apcaw.sign` / `apcaw.verify` |
| WavMark | *WavMark: Watermarking for Audio Generation*（arXiv:2308.12770v3，<https://arxiv.org/abs/2308.12770>）；官方实现 <https://github.com/wavmark/wavmark> | `WavMark/upstream/wavmark/`（MIT，未修改模型代码）；`WavMark/src/` 为项目推理包装与长音频协议；Official step 59000 权重 |

> 本仓库不包含论文 PDF、LaTeX 源、完整训练数据集或历史训练检查点；只保留可运行源码、文档和精选聚合结果。

## 9. 实际实现功能

- **登录与账号标签**：本地初始化 `admin` / `teacher` 两个账号，无注册；PBKDF2-HMAC-SHA256 密码哈希，HMAC 签名 HttpOnly/SameSite=Lax 会话 Cookie。两账号当前没有不同的 API/前端权限，不构成细粒度 RBAC 或多租户隔离；受保护产物仅要求有效登录态，没有按创建者隔离。
- **APC**：固定 WB profile、默认 `Options()`；输入音频归一化到 44.1 kHz 单声道 PCM16，调用官方 `apcaw.sign` 后写盘回读并调用官方 `apcaw.verify` 做闭环校验；支持服务器演示公钥或上传公钥验证，返回 `verified`、提取消息、签名状态、错误类型、候选/RS/签名检查信息与 SNR。
- **WavMark**：支持 `official` 与 `wavmark_cv` 两模型；32-bit 消息（10-bit pattern + 22-bit payload）；复用 `embed_repeated` 长音频协议（1 秒 EUL + 100 ms guard，SNR 控制，尾部保持原样）；1.0–1.1 秒单片段 guard=0；不足 1 秒拒绝；输出 16 kHz PCM16、BER、Exact Rate、SNR、PESQ 和协议分片信息。
- **前端**：原生 HTML/CSS/JS，无外部 CDN；登录页、首页、APC、WavMark、案例可视化四页面；真实波形/频谱 Canvas、双音频播放器、结果/下载按钮、案例图表。
- **安全与资源**：multipart 解析前鉴权与总字节数/时间限制；APC 单文件 12 MiB、WavMark 20 MiB，最长 30 秒；并发各 1，排队/超时保护；结果 TTL 1 小时；请求目录 UUID 白名单；日志不输出密码、私钥、完整消息或原始音频。
- **案例展示**：只读展示 APC/WavMark 真实聚合实验结果、8 张本地产图与来源 SHA256，不展示未运行实验。
- **部署工具**：`scripts/setup_cpu.sh` 统一完成精确 CPython、离线 wheelhouse、三套独立 venv、配置生成、严格校验与安全初始化；`start.sh` / `stop.sh` / `status.sh` / `smoke_test.sh` 提供助教入口。
- **云端部署与准备**：`tunnel` 与 `website` 两种配置模板、systemd 与 Nginx 模板、离线 Python-version 锁与启动校验；用户已提供 W4 在华为云 ECS 上真实安装、SSH 隧道访问与算法运行结果（用户说明截图已在另一图像输入 ChatGPT 查看，本工作区未收到文件、未独立视觉复核）；W6 发布版仅在本机隔离验收（含 W6.9 远程 clone 通过），未在 ECS 部署。

## 10. 系统架构

```text
浏览器（同源 Cookie，原生 HTML/CSS/JS）
   │
   ▼
FastAPI 网关 deployment/.venv（Python 3.11.9，单 Uvicorn worker）
   │  鉴权 / 上传保护 / 限流 / 并发信号量 / 超时 / TTL 清理 / 脱敏日志
   ├── asyncio 子进程 ──> services/apc_worker.py
   │                      APC/.venv（Python 3.11.9，apcaw 1.0.0）
   │                      apcaw.sign / verify + 官方 PCM16 闭环
   └── asyncio 子进程 ──> services/wavmark_worker.py
                          WavMark/.venv（Python 3.10.22，torch/torchaudio 2.5.1+cpu）
                          load_eval_model + 1 秒推理 + embed_repeated + 有界解码
```

三套环境相互独立，不复制 Conda 环境，也不把 APC/WavMark 依赖合并安装。详细说明见 [docs/architecture.md](docs/architecture.md)。

## 11. 最终发布版浏览器截图与验收边界

本轮在 W6 隔离 CPU 环境使用当前 LibriSpeech CC BY 4.0 示例音频执行 Firefox 162 headless，**16/16 项 DOM 自动化断言通过，68.0 秒**；覆盖 APC、Official/CV 编解码、两次真实 WAV 下载、案例、teacher 登录及最终登出。当前接口无法呈现图片供视觉检查，因此截图已捕获但未视觉复核，**整体 GUI/visual gate 仍为 INCOMPLETE**，不能说完整视觉验收通过。

下列图片均来自本轮最终流程；不再使用历史样例截图充当最终版本。它们不构成已经视觉复核的质量结论。

| 首页 | APC 签名 |
|---|---|
| ![W6 首页，未视觉复核](docs/images/w6-final/02_admin_login_home.png) | ![W6 APC 签名，未视觉复核](docs/images/w6-final/03_apc_sign.png) |
| APC 错误验证 | Official 编码 |
| ![W6 APC unsigned，未视觉复核](docs/images/w6-final/05_apc_unsigned_verify.png) | ![W6 Official 编码，未视觉复核](docs/images/w6-final/06_official_encode.png) |
| CV 编码 | CV 解码 |
| ![W6 CV 编码，未视觉复核](docs/images/w6-final/09_wavmark_cv_encode.png) | ![W6 CV 解码，未视觉复核](docs/images/w6-final/11_wavmark_cv_decode.png) |
| 案例 | 最终登出 |
| ![W6 案例，未视觉复核](docs/images/w6-final/12_cases.png) | ![W6 登出，未视觉复核](docs/images/w6-final/16_teacher_final_logout.png) |

16 张最终状态截图在 `docs/images/w6-final/`，机器可读摘要为 `results/deployment/browser_acceptance_summary.json`。旧 14 张截图与 `browser_acceptance_baseline.json` 保留为历史基线，不计入本轮通过项。未验证其他浏览器/移动端/听感；当前尚缺人工或支持图像的工具完成视觉复核。

## 12. 项目目录结构

```text
audio-protection-platform/
├── README.md
├── .gitignore
├── RELEASE_MANIFEST.csv             # 发布文件清单（路径/大小/SHA256，不含自身）
├── APC/
│   └── upstream/apcaw-python/        # 官方 APC 源码、LICENSE、README、pyproject
├── WavMark/
│   ├── upstream/wavmark/             # 官方 WavMark 源码与 MIT LICENSE
│   ├── src/                          # 项目推理包装、长音频协议、指标与 CV 模型结构
│   └── checkpoints/                  # 权重安装目标（权重不进入 Git）
├── deployment/
│   ├── api/                          # FastAPI 网关、鉴权、限流、上传保护、过程桥接
│   ├── services/                     # APC/WavMark worker 与音频特征
│   ├── frontend/                     # index.html / CSS / JS / 受保护图片与示例音频
│   ├── config/                       # tunnel/website 模板与真实案例 JSON
│   ├── deploy/                       # systemd、Nginx、logrotate 模板（未安装）
│   ├── requirements/                 # 三套 CPU 运行环境版本锁
│   └── scripts/                      # cloud_setup/configure/validate/init/run 复用工具
├── scripts/
│   ├── install_weights.sh/.py        # 权重包校验与安装
│   ├── install_python.sh             # 精确 CPython 3.11.9 / 3.10.22
│   ├── prepare_wheelhouse.sh         # 离线 wheelhouse 生成
│   ├── setup_cpu.sh                  # 一键环境/配置/初始化
│   ├── check_env.sh                  # 环境与权限校验
│   ├── start.sh / stop.sh / status.sh
│   └── smoke_test.sh / smoke_test.py # 真实 HTTP 端到端冒烟
├── assets/audio/                     # LibriSpeech CC BY 4.0 示例与署名
├── docs/                             # 安装、架构、实验、案例、许可、发布指南
├── results/
│   ├── apc/                          # 精选 APC 汇总表、诊断 JSON、精选图
│   ├── wavmark/                      # 精选 WavMark 聚合 CSV、图、postcheck
│   └── deployment/                   # pytest JUnit、浏览器摘要
└── docs/images/                      # 14 张历史基线；w6-final/ 为本轮 16 张未视觉复核截图
```

## 13. APC 功能使用示例

### 13.1 浏览器

1. 登录后进入 **APC** 页面。
2. 在“签名并验证”上传 10 秒示例音频或自备音频（≤30 秒、≤12 MiB），输入 UTF-8 消息（1–159 字节），点击签名。
3. 查看 `verified=true`、`signature_status=valid`、提取消息、波形/频谱与音频播放器；下载 `watermarked.wav` 或 `result.json`。
4. 切换到“验证音频”，上传刚下载的水印 WAV 并使用服务器演示公钥，应得到 `verified=true`；上传未签名原音应得到 `verified=false`（HTTP 200，算法验证失败）。

### 13.2 HTTP API

```bash
BASE=http://127.0.0.1:8000
# 登录并保存 cookie（密码请从 local_credentials.txt 读取，不要写死）
curl -sS -c /tmp/apc.cookie -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<从 local_credentials.txt 读取>"}' \
  "$BASE/api/auth/login"

curl -sS -b /tmp/apc.cookie \
  -F audio=@deployment/frontend/assets/samples/apc_demo_10s.wav \
  -F message='课程演示：内容签名 2026' \
  "$BASE/api/apc/sign"
```

API 完整字段与错误类型见 [docs/api_reference.md](docs/api_reference.md)。响应的 `files.watermarked_wav` / `files.result_json` 需要登录 Cookie 才能下载。

## 14. WavMark Official / CV 使用示例

### 14.1 浏览器

1. 进入 **WavMark** 页面，选择 `Official WavMark` 或 `WavMark-CV Final (step 69350)`。
2. 上传 1–30 秒音频（推荐“使用示例音频”8.02 秒；≤20 MiB），输入 32 位二进制消息（默认预填），点击嵌入。
3. 查看 BER、Exact Rate、SNR、PESQ、10-bit pattern + 22-bit payload、长音频分片与尾部信息；下载水印 WAV/结果 JSON。
4. 使用“使用此结果去提取”或切换 Decode 页面，上传水印 WAV、选择同一模型并输入参考消息，查看 BER/Exact、`decode_status` 和分片详情。

### 14.2 HTTP API

```bash
BASE=http://127.0.0.1:8000
curl -sS -b /tmp/apc.cookie \
  -F audio=@deployment/frontend/assets/samples/wavmark_demo_8s.wav \
  -F message='11001010110100101101001011010010' \
  -F model='official' \
  "$BASE/api/wavmark/encode"
```

将响应中的 `files.watermarked_wav` 文件重新上传到 `/api/wavmark/decode`，同时传 `message` 和 `model` 即可得到闭环指标。`official` 与 `wavmark_cv` 使用相同接口，区别是 `model` 参数。

## 15. 实际实验结果与评价指标

完整数值与来源见 [docs/experiment_results.md](docs/experiment_results.md)，结果文件位于 `results/`。核心真实结果摘要：

### APC

- PCM16 主实验 1,905 clips × 8 条件：**15,180 / 15,240 verified（99.61%）**，论文为 15,185 / 15,240；OGG 128k 为 1,869/1,905（98.11%），FLAC 与 identity bit-exact。
- Identity 质量：PESQ-WB 3.8145、STOI 0.99596、SNR 21.317 dB、PSNR 41.116 dB；论文为 PESQ 3.82、STOI 0.996、SNR 21.4 dB。
- 负控制：Phase 5A 五个配置共 85,725 次 wrong-key/unsigned 调用，0 accepted，0 execution error；Phase 4/4B 另各为 0 接受。
- 消融 Table 2：`phase_frames8` ΔPESQ +0.4341（论文 +0.432）、`tail_zero` +0.2009（论文 +0.201）、`header_only` 0、`erasure0` 0、`legacy_four` +0.5991（重建口径）。
- PCM16 量化诊断：3 个 clip 在签名域通过但 PCM16 写回后失败，已如实记录为额外失败来源。

### WavMark（Protocol B，seed 42，1,600 hosts）

| 指标 | Official | WavMark-CV Final |
|---|---:|---:|
| 攻击均值 BER | **3.650%** | **6.473%** |
| Clean BER | **0.727%** | **3.912%** |
| Exact Rate（全条件） | **68.337%** | **64.596%** |
| Clean Exact Rate | **91.50%** | **76.13%** |
| SNR（dB） | **37.752** | **33.865** |
| PESQ-WB | **4.323** | **3.659** |

- CV 在 Common Voice（攻击 BER 1.114%）和 LibriSpeech（0.459%）上低于 Official（2.379% / 1.651%），但在 AudioSet/FMA 上更高；不应宣传 CV 全面优于 Official。
- WavMark-CV 是 Common Voice-only 从零训练 69,350 step 的课程基线，不是论文四数据集配方复现；E03 长音频结果仅描述性（Official 历史溯源缺口、PESQ 79/80、postcheck `ok=false`）。
- 历史 CPU 微基准：Official 1 秒 encode/decode 均约 0.46 秒、CV 约 0.43/0.45 秒（4 threads，共享 Xeon）；不是云端 SLA。

## 16. 案例可视化与结果分析

前端案例页读取鉴权接口 `/api/cases`，展示 APC Phase 4/E07 风险与负控制、WavMark Protocol B/E03 对比、8 张真实图；每张图的来源与原文件 SHA256 记录在 `deployment/config/cases_data.json`。

- 详细分析：[docs/case_analysis.md](docs/case_analysis.md)（9 个案例，含输入、参数、输出、指标与分析）。
- 精选图：`results/apc/figures/`、`results/wavmark/figures/`。
- 关键案例：本轮截图见 `docs/images/w6-final/`：APC 正确签名/验证（03/04）、未签名失败（05）、Official（06/08）、CV（09/11）、案例（12）。

演示音频已替换为来源明确、可再分发的 **LibriSpeech CC BY 4.0** 文件（见 `assets/audio/LibriSpeech_ATTRIBUTION.txt` 与 `docs/third_party_licenses.md`），不把旧实验室示例录音混入公开仓库；历史图表与数值未修改。

## 17. 华为云部署成果与当前边界

**用户确认/提供：**北京四区域 ECS `audio-protection-ecs`（4 vCPU、8 GiB RAM、80 GiB SSD、Ubuntu 22.04.5 LTS）已购买，EIP 与 SSH key 已配置，费用 387 元由代金券抵扣，SSH 登录成功。用户还确认/提供了部署目录 `/opt/audio-platform/release`、普通服务用户 `audioapp`、Python 3.11.9/3.10.22、三套 `.venv`、仅监听 `127.0.0.1:8000`、Windows 通过 SSH 本地转发访问 `127.0.0.1:18000`、健康检查 `status=ok`；系统识别内存 7.4 GiB、可用 6.7 GiB、根分区剩余 66 GiB。上述均为用户提供信息，助手未连接 ECS 独立复核。

**W4 云端真实运行（2026-12-25，用户提供截图文字记录；用户说明截图已在另一图像输入 ChatGPT 对话中查看，本工作区未收到文件、未独立视觉复核或归档）：**

| 项目 | 云端真实结果 |
|---|---|
| APC 签名 / 正确验证 | 299 ms / 212 ms；`verified=true`；正确提取 `APC 课程演示：内容签名 2026` 并通过 Ed25519 验签 |
| APC 错误验证 | 1.76 s；`verified=false`，`RS_DECODE_FAILED`（RS 解码失败，不是 `SIGNATURE_INVALID`） |
| Official WavMark（8.02 s） | 6.92 s；BER 0.00%（0/32）、Exact 100%、SNR 33.95 dB、PESQ 4.643（PESQ-WB raw MOS）、精确恢复成功 |
| WavMark-CV step 69350（8.02 s） | 17.48 s；BER 46.88%（15/32）、Exact 0%、SNR 35.40 dB、PESQ 4.637、pattern 相似度 0.50 < 阈值 0.80，闭环恢复失败（失败证据保留） |
| 真实案例页面 | 可打开；APC Phase 4 主实验 15,240 案例，verified 15,180/15,240，Identity 1,902/1,905（99.84%），`CONDITIONAL_PASS`；E03 Official 来源链缺口保留 |

**W4/W6 区分与未采用项：**云端运行的是 W4，不是 W6 发布版；W4 云端单次演示不能替代 W6 本机验收或远程 clone 验收。W6.1 本地隔离验收仍为 APC 通过、Official/CV BER 0.0%/Exact=true、SNR/PESQ 与 34.468 s HTTP smoke 记录（见 [docs/experiment_results.md](docs/experiment_results.md)），两套证据不得混写。W4/W6 演示音频不同（W4 为 CC0 合成音，W6 为 LibriSpeech 衍生音），W4/W6 的 WavMark 核心代码/权重配置/阈值/PESQ 实现一致；云端 CV 失败原因与未确定项详见 [docs/cloud_w4_acceptance_report.md](docs/cloud_w4_acceptance_report.md)。当前仅通过 SSH 隧道访问，不是公开域名网站；备案未办理（课程老师说明本次验收不要求）、TLS/公开 HTTP 未使用、Nginx 状态未核实；systemd 查询仅见华为云监控 `ces-uniagent.service`，未配置应用开机自启动；云端 CPU PyTorch 版本待终端截图确认。截图应按 [docs/images/cloud-w4/README.md](docs/images/cloud-w4/README.md) 脱敏归档后再做视觉复核。

## 18. 常见问题和排查

| 问题 | 排查与处理 |
|---|---|
| 提示需要精确 Python 3.11.9 / 3.10.22 | 运行 `bash scripts/install_python.sh`（需 uv），或用 `--py311/--py310` 指定绝对路径；不要改用近似版本 |
| `setup_cpu.sh` 提示权重缺失/不一致 | 下载真实权重 zip，核对 SHA256，运行 `bash scripts/install_weights.sh <zip>`；不要覆盖不一致的已有文件 |
| 海外/国内下载 wheel 很慢 | 先设置 `PIP_INDEX_URL` 与 `PYTORCH_CPU_FIND_LINKS`（见 `docs/cpu_install.md`）；或使用离线 wheelhouse |
| `start.sh` 说缺少 pidfd | 该 Python 构建没有 `os.pidfd_open`/`signal.pidfd_send_signal`，脚本拒绝按 PID 误杀；改用 `bash scripts/start.sh --foreground` |
| 端口被占用 | 不要杀别人进程；在首次配置前运行 `--port 8001`，或停止后归档旧云配置再重配（见 `docs/cpu_install.md`） |
| `smoke_test.sh` 某 WavMark BER 非 0 | 看报告中的 `status`/`algorithm_roundtrip_status`、输入音频和模型；低置信时看 `decode_status` 与 32 位消息；不要改阈值伪造成功 |
| `/api/auth/login` 401 | 账号密码从 `deployment/.runtime/local_credentials.txt` 读取；确认访问 `127.0.0.1` 同源地址 |
| 模型缺失 503 `MODEL_UNAVAILABLE` | 检查 `WavMark/checkpoints/` 两文件与 SHA256；重新运行 `install_weights.sh` |
| 找不到 `/assets/samples/...` | 受保护资源必须通过 `/api/samples/...` 且登录后访问；直接静态路径返回 404 是设计行为 |
| 想检查日志是否泄漏秘密 | 只查看 `.runtime/logs/` 与 smoke 报告；不要把 `.runtime` 或账号文件提交；如疑泄漏，停服务并轮换账号/密钥 |

## 19. 项目局限与未验证事项

- 只有 `admin`/`teacher` 两个账号标签且功能权限相同，没有细粒度 RBAC、多租户或每用户 artifact ACL；登出不会撤销已泄露的无状态 token，改密需同时轮换 session secret。
- 平台 Web 解码是有界网格/偏移搜索，不是完整离线 BFD；WavMark worker 每次请求按需加载模型，延迟包含导入/加载开销。
- 端到端测试依赖 CPU 算力；当前未验证 Chrome/Edge/Safari、移动端、WSL2、Windows 原生、真实云并发/性能。
- 发布包不含训练数据、完整历史结果、原始演示录音、论文 PDF 或训练日志；只含精选举证和可公开再分发音频。
- WavMark-CV 权重无单独第三方许可文件；公开再分发授权需课程负责人确认。
- 本 Agent 没有执行 GitHub push，也未连接或修改 ECS；GitHub Public 仓库由用户手动创建，W6.3 首次 push 与 2026-12-26 W6.9 真实远程 clone 验收已完成，W6.9 验收记录 commit 需用户后续 push。权重网盘分享由用户手动创建并提供，助手未上传、未联网验证分享内容或授权；W6.9 权重安装使用工作区本地同哈希副本。W4 云端截图尚未收到工作区（用户说明已在另一图像输入 ChatGPT 中查看），W6 仍未在 ECS 部署。

## 20. 真实贡献说明

按仓库实际文件与实验产物可核查的贡献：

- **APC 复现**：完成官方实现封装、PCM16 闭环、LibriSpeech test-clean 1,905-clip 主表、错误密钥/未签名控制、消融与 QIM Δ 操作点实验，以及失败诊断与协议文档。
- **WavMark 复现与 CV 训练**：完成 Official 长音频/评估流水线、Common Voice-only 33 步课程（阶段）从零训练 WavMark-CV 69,350 step、Protocol A/B/E03 聚合与 bootstrap/审计、训练/质量表与最终图。
- **统一平台**：实现 FastAPI 网关、APC/WavMark 独立 worker、上传/认证/限流/超时/清理/脱敏、原生前端四页面、真实案例可视化、本地浏览器验收与测试。
- **部署与发布准备**：三独立环境锁与 CPU wheel 方案、cloud 配置/校验/初始化/启停工具、W4 云前置准备与真实 W4 云端部署/演示证据同步、W6 发布目录/权重包/助教脚本/发布检查。
- 第三方 APC/WavMark 源码与已有论文/实验思想不属于本项目自写；具体来源与许可见“原论文与官方来源”和 `docs/third_party_licenses.md`。

## 21. 参考文献与第三方许可

1. Y. Yang et al., *Asymmetric Phase Coding Audio Watermarking*, arXiv:2605.07241v3（以项目 `APC/papers/` 原论文记录为准）。
2. G. Chen et al., *WavMark: Watermarking for Audio Generation*, arXiv:2308.12770v3.
3. V. Panayotov et al., *LibriSpeech: an ASR corpus based on public domain audio books*, ICASSP 2015；OpenSLR SLR12。
4. APC 官方源码：<https://github.com/GY19A/asymmetric-phase-coding-audio-watermarking>（BSD-2-Clause）。
5. WavMark 官方源码：<https://github.com/wavmark/wavmark>（MIT）。
6. 许可与数据来源清点：[docs/third_party_licenses.md](docs/third_party_licenses.md)。

详细部署与验收文档：

- [docs/cpu_install.md](docs/cpu_install.md)
- [docs/experiment_results.md](docs/experiment_results.md)
- [docs/case_analysis.md](docs/case_analysis.md)
- [docs/cloud_deployment.md](docs/cloud_deployment.md)
- [docs/cloud_w4_acceptance_report.md](docs/cloud_w4_acceptance_report.md)
- [docs/public_release_audit.md](docs/public_release_audit.md)
- [docs/w6_9_remote_clone_acceptance.md](docs/w6_9_remote_clone_acceptance.md)
- [docs/api_reference.md](docs/api_reference.md)
- [docs/submission_audit.md](docs/submission_audit.md)
- [docs/clean_install_test_report.md](docs/clean_install_test_report.md)
- [docs/github_publish_guide.md](docs/github_publish_guide.md)
- [docs/manual_todo.md](docs/manual_todo.md)
- [docs/user_remaining_actions.md](docs/user_remaining_actions.md)
- [docs/permissions_audit.md](docs/permissions_audit.md)
- [docs/final_release_audit.md](docs/final_release_audit.md)
- [docs/final_release_changes.md](docs/final_release_changes.md)
- [docs/cloud_evidence_collection_guide.md](docs/cloud_evidence_collection_guide.md)
