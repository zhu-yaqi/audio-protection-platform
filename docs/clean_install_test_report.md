# W6 全新隔离安装与运行验收报告

日期：2026-12-20（补充修订记录；原 W6 运行日志时间戳为 2026-12-25，须与实际主机日期核对后再对外引用）。目标：在不借用实验室原 Python 环境、权重路径、配置、缓存、账号和密钥的前提下，按助教视角验证发布目录与脚本。

## 1. 验收环境与独立性

- 主机：Ubuntu 22.04.5 LTS x86_64，仅 CPU；未使用 GPU；系统有 `gcc`/`make`、`libsndfile1`，未安装 `ffmpeg` 命令。
- 发布副本：从 `audio-protection-platform/` 复制到全新的私有验收目录 `deployment/.validation/w6-clean/audio-protection-platform`（9.8 MiB），复制后无权重、无 venv、无配置、无 runtime。
- 精确 Python：在本轮用独立 `uv python install` 下载安装新的 CPython **3.11.9** 与 **3.10.22** 到专属 `.pythons/`（约 169 MiB），不是原 `APC/.conda` 或 `WavMark/.conda`。
- Wheelhouse：在本轮用 `scripts/prepare_wheelhouse.sh` 从 PyPI 与 PyTorch CPU 索引重新下载/构建 68 个 wheel（约 372 MiB，含 `torch==2.5.1+cpu`、`torchaudio==2.5.1+cpu`、`apcaw==1.0.0`、`wavmark==0.0.3`、从源码构建的 `pesq==0.0.4`），三套锁的离线解析检查通过；随后打为可选制品 `audio-protection-wheelhouse-cp310-cp311-linux-x86_64-v1.0.zip`（382,163,812 bytes，SHA256 `8312cb159aad4fa51fd2c23ed007846a7d97a16591bc894138a51e61df7ff15e`）。
- 权重：使用外部 `audio-protection-weights-v1.0.zip`（SHA256 `0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`）重新安装；未从原研究目录复制权重。
- 配置/账号/密钥：由 `setup_cpu.sh` 在验收副本中新生成；未使用原 `deployment/.runtime` 或 `.runtime` 账号/密钥。

## 2. 实际执行步骤与结果

### 2.1 权重校验与安装

命令：

```bash
bash scripts/install_weights.sh /path/audio-protection-weights-v1.0.zip
bash scripts/install_weights.sh --check-installed
```

结果：两权重均安装成功，SHA256/大小与清单一致；重复执行输出 `already installed`。另在独立最小目录验证：

- 目标已有校验不一致文件时安装失败（rc=1），原文件未被覆盖；
- 篡改压缩包（修改 README 内容）时因压缩包 SHA256 不一致被拒绝（rc=1）。

### 2.2 三套独立 CPU 环境与初始化

命令：

```bash
bash scripts/setup_cpu.sh --offline --wheelhouse /path/to/w6-wheelhouse --port 8123 --cores 4
```

结果：

- 依次创建 `deployment/.venv`（Gateway 3.11.9）、`APC/.venv`（APC 3.11.9）、`WavMark/.venv`（WavMark 3.10.22），三个 `sys.prefix` 独立；`pip check` 均为 `No broken requirements found.`。
- 严格校验全部通过：精确版本、锁内包版本、bundled APC/WavMark 源码 origin、CPU-only PyTorch（`torch.version.cuda is None`）、两个权重 SHA256、CV step 69350。
- `cloud_configure.py` 生成 `deployment/config/app.cloud.local.json`（回环、关闭 docs、并发各 1、4 线程配置）。
- `cloud_init.py` 新生成 APC Ed25519 keypair、session secret、admin/teacher 账号，凭据仅写入 `.runtime/local_credentials.txt`（0600），终端未打印密码。
- 环境占用（`du -sh`）：Gateway 45 MiB、APC 263 MiB、WavMark 1.3 GiB、`.pythons` 169 MiB、wheelhouse 372 MiB。
- 再次执行同参数 `setup_cpu.sh --offline --wheelhouse ...`：保留既有三套 ready venv、配置与 runtime，重新校验通过，确认幂等且不重置凭据。

### 2.3 环境检查与启停

命令：`bash scripts/check_env.sh`、`bash scripts/start.sh`、`bash scripts/status.sh`、`bash scripts/stop.sh`。

结果：

- `check_env.sh`：显示平台/OS/精确 Python/两权重/控制 Python pidfd/配置/完整校验/`libsndfile` 均 OK；因系统未装 `ffmpeg` 给出 WARN（WAV 路径不受影响）。
- `start.sh`：通过 pidfd 管理启动回环 `127.0.0.1:8123`，随后 `/api/health` 返回 ok。
- `status.sh`：显示 `running (managed loopback gateway)` 与 `health: ok`；`stop.sh` 仅停止记录的进程，之后 `status.sh` 返回 3 且无监听。
- 重启流程成功完成（start → smoke → stop → start → smoke → stop）。

### 2.4 真实 HTTP Smoke Test

第一次运行（修复 smoke 脚本 SNR/PESQ 取值来源前）已通过，39.057 s；修正为记录 encode 阶段 SNR/PESQ 后第二次运行 **37.390 s，status=pass**。证据：`results/deployment/clean_install_smoke.json`。

| 检查 | 实测结果 |
|---|---|
| 健康/未登录/文档/直接静态资源 | health 200；`/api/status` 未登录 401；`/api/docs` 404；直接 `/assets/samples/...` 与 `/assets/cases/...` 404 |
| admin 登录与模型状态 | 登录成功；`official`、`wavmark_cv` 均 available；CV step 69350 |
| APC 签名/验证（CC BY 4.0 10 s 示例） | sign 0.359 s、verify 0.323 s；`verified=true`、闭环通过；未签名原音验证 1.061 s，`verified=false`，`error_type=SIGNATURE_INVALID` |
| Official 8.02 s 编码/解码 | encode 10.619 s、decode 7.092 s；7 段编码、0 skip、尾部 0.32 s；BER **0.0%**、Exact **true**、`decode_status=ok`、SNR **33.9458 dB**、PESQ **4.0079** |
| WavMark-CV 8.02 s 编码/解码 | encode 10.870 s、decode 6.665 s；6 段编码、1 skip（SNR gate）、尾部 0.32 s；BER **0.0%**、Exact **true**、`decode_status=ok`、SNR **26.6496 dB**、PESQ **2.3195** |
| 案例与受保护资源 | `/api/cases` 200，22 条来源；案例 PNG 200；受保护示例音频下载 200 |
| teacher 权限与登出 | teacher 登录成功，`/api/status` 与 `/api/cases` 200；登出后 `/api/status` 401，先前产物 URL 亦 401 |
| 隐私检查 | smoke 输出与结果 JSON 未含私钥路径/秘密 token，报告字段脱敏 |

补充 1.0 秒边界（真实 API，`results/deployment/one_second_smoke.txt`）：

- Official：`single_fragment_no_guard=true`，1 段、0 skip、尾部 0；解码 `ok`、BER 0.0%、Exact true、SNR 33.1435 dB、PESQ 3.999。
- WavMark-CV：同上单片段；解码 `ok`、BER 0.0%、Exact true、SNR 23.2974 dB、PESQ 2.6649。

### 2.4.1 W6.1 GUI 后真实 HTTP 回归

在最终 Firefox GUI 自动化（16/16 DOM 断言）之后，于同一隔离发布副本重新启动 8123 回环网关并执行 `bash scripts/smoke_test.sh`，随后停止服务。GUI 后第一次即通过（38.185 s，exit 0）；同步最新安装发现脚本后再次以相同方式复跑，最终结果为 **34.468 s，status=pass，algorithm_roundtrip_status=exact**，外层命令退出码 0：

- APC（最终复跑）：签名 0.386 s、验证 0.314 s，`signed_verified=true`；未签名原音 0.925 s，`unsigned_verified=false`、`error_type=SIGNATURE_INVALID`。
- Official（8.02 s 示例）：encode 10.562 s、decode 6.054 s；7 段、0 skip、尾部 0.32 s；BER **0.0%**、Exact true、`decode_status=ok`、SNR **33.9458 dB**、PESQ **4.0079**。
- WavMark-CV（8.02 s 示例）：encode 9.572 s、decode 6.251 s；6 段、1 skip、尾部 0.32 s；BER **0.0%**、Exact true、`decode_status=ok`、SNR **26.6496 dB**、PESQ **2.3195**。
- 案例与受保护资源：22 条来源、案例图片与示例音频下载通过；teacher 登录通过，登出后产物 401；报告字段不含私钥路径。
- 脱敏报告：`results/deployment/w61_http_smoke.json`（最终复跑；私有的第一次/最终原始报告留在隔离副本的 `.runtime/smoke-reports/`，不进入发布目录）。

### 2.5 端口冲突、模型缺失与错误提示

- 占用 8123 启动临时监听后执行 `start.sh`：返回 rc=1，报 `Address already in use`，原临时监听仍存活（未被误杀）。随后发现“刚停止服务后立即重启”会因 TCP TIME_WAIT 被预检误拒绝；已在 `cloud_run.py`/`setup_cpu.sh` 预检 socket 设置 `SO_REUSEADDR`（仍拒绝活跃监听），重新测试重启成功。
- 将 Official 权重临时移走后：
  - `check_env.sh` rc=1，明确提示 `model weights missing or checksum mismatch` 与缺失文件校验失败；
  - `start.sh` rc=1，严格校验失败，未启动服务；
  - 服务运行中移走官方权重时，真实 `POST /api/wavmark/encode` 返回 HTTP **503**、`error_type=MODEL_UNAVAILABLE`、`所选模型权重文件不可用`；
  - 恢复权重后 `check_env.sh` 重新 PASS。

### 2.6 runtime 权限与日志敏感信息扫描

在验收副本中检查权限：`.runtime` 0700；`apc_demo.sk`、`accounts.json`、`session_secret`、`local_credentials.txt` 均 0600 且非符号链接。

对 29 个日志/报告/输出文件扫描本次随机生成的 admin/teacher 密码、APC 私钥片段/hex、session secret 的实际值：**0 命中**。未在报告中打印任何秘密值。该扫描只覆盖本次产生的文件/值，不构成任意编码或所有可能秘密形式的证明。

## 3. 测试中发现并修正的发布脚本问题

1. `prepare_wheelhouse.sh` 最初使用 `pip download --no-binary=:all:` 获取 PESQ 源码，导致 pip 连构建依赖也从源码构建并因缺 `autoreconf` 失败；改为 `--no-binary=pesq`，构建依赖使用 wheels。
2. wheelhouse 离线解析自检最初在 uv 管理的 base Python 上运行 `pip install --dry-run`，被 PEP 668 `externally-managed-environment` 拒绝；改为在临时 builder venv 中做 dry-run，未修改系统/base Python。
3. `check_env.sh`/`status.sh` 在服务未启动时打印 Python traceback；已捕获连接异常并简洁输出。
4. `check_env.sh` 因 `pipefail` + `grep -q` 提前关闭管道导致 `libsndfile` 误报；已调整检测命令。
5. `smoke_test.py` 初版把 encode 的 SNR/PESQ 从 decode 响应的 `metrics` 取（decode 无原始宿主，为 null）；已改为从 encode 结果读取。
6. `cloud_run.py`/`setup_cpu.sh` 端口预检无 `SO_REUSEADDR`，短时间重启受 TIME_WAIT 影响；已修正并复测通过。
7. 旧 W4 包中前端登录提示、auth 报错文本与默认解释器路径仍引用 `setup_local.sh`/`.conda`；发布副本已改为发布入口与 `.venv`，不影响算法。
8. 复制的 `phase4_closed_loop_diagnostic.json` 含原工作区绝对路径，发布副本已脱敏为相对路径。

## 4. 未验证项与边界

- **远程 GitHub 克隆验收**：W6.9 已于 2026-12-26 从 Public 仓库 <https://github.com/zhu-yaqi/audio-protection-platform> 的真实远程 commit `de79bd542ac3b44c3e9d319b64d36dc4b35a8523` clone 到全新目录，并完成精确 Python、权重、联网三套环境、`check_env.sh`、真实 HTTP smoke、Firefox GUI 与停止清理；结论 **PASS**，详见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md) 与 [w69_remote_clone_acceptance.json](../results/deployment/w69_remote_clone_acceptance.json)。本页 W6.1 的离线隔离验收结果保持不变。
- **华为云 ECS 状态**：用户已确认 ECS 购买与 SSH 登录，并提供了 2026-12-25 W4 在 ECS 上真实安装、SSH 隧道访问和算法运行结果；用户说明真实截图已在另一支持图像输入的 ChatGPT 对话中查看，但本工作区未收到截图文件，未独立视觉复核或归档。本报告未连接 ECS，未核验云端实际 checkpoint 哈希、CPU PyTorch 版本、W6 安装/功能运行、域名/备案/TLS、Nginx/systemd 或云端性能。W4 云端证据不能代表 W6 ECS 验收；详见 [cloud_w4_acceptance_report.md](cloud_w4_acceptance_report.md)。
- W6.1 当时 Firefox 原生 GUI DOM 16/16 PASS（68.0 秒）；两模型真实下载、teacher 和登出均执行。W6.1 截图视觉 gate 保持 INCOMPLETE，详见 `browser_acceptance_summary.json`；W6.9 另从远程 clone 再次执行 GUI DOM 16/16 PASS 并抽样视觉查看 6 张截图，见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md)。
- W6.1 GUI 后 HTTP smoke 已复跑通过（38.185 s 与 34.468 s 两次）；APC 验证通过、两模型 BER 0.0%/Exact true、SNR/PESQ 见 2.4.1。它验证本地 API 回归，不证明视觉或云端部署。
- 先前 `install_python.sh` 的完整 wrapper 下载测试以外部 180 秒预算中断；本轮另在全新用户态目录执行完整 wrapper 下载，两种网络路径的结果/耗时见本报告第 5 节。
- 未测试 30 秒音频、低置信度/偏移搜索极端分支、并发排队/长稳/压测、移动端/其他浏览器、Windows/WSL2。
- 系统未安装 `ffmpeg` 命令，本次只实际验证 WAV 示例；不声称所有压缩编码格式均可用。
- Wheelhouse 是本次重新构建并校验的制品；版本锁固定版本，不是 wheel-hash 供应链锁。

## 5. 补充 Python 安装器验收记录

本轮先在空目标运行 wrapper（uv 0.13.7，HTTP read timeout 120 秒、重试 5）。继承默认代理环境的下载 **1,777 秒**后未完成，在确认日志/磁盘停滞后终止，退出码 **143**；该尝试不通过。

随后在另一个全新用户态目录、新 UV/XDG 缓存中，用环境变量白名单启动同一 wrapper，**仅为该子进程移除六个代理变量**，不改 HOME、系统网络或系统 Python。`UV_HTTP_TIMEOUT=120 UV_HTTP_RETRIES=2 UV_NO_CONFIG=true`，外部总预算 600 秒。结果：**9.592 秒、exit 0**；含独立版本探测共 **10.142 秒**，3.11.9 / 3.10.22 都来自完成安装路径（非 `.temp`）。uv 仍为 0.13.7，未升级，子进程清理后无残留。

实际命令的可移植形式（仓库根目录；网络无需代理且组织允许直连时才用）：

```bash
env -u HTTPS_PROXY -u HTTP_PROXY -u ALL_PROXY \
    -u https_proxy -u http_proxy -u all_proxy \
    UV_HTTP_TIMEOUT=120 UV_HTTP_RETRIES=2 UV_NO_CONFIG=true \
    bash scripts/install_python.sh
```

安装后增加的唯一下载发现修订为排除 uv `.temp`。完整下载使用的脚本 SHA256 为 `0de6e6e3143d4a7d76a59c276828019cffa915d25abb247eb43c08c77139be7c`；最新脚本 SHA256 为 `9fc1e6080ee2c93869de0005cc390043112db739d144666c364e0fd2b95e7c3e`，在新下载解释器上的发现分支 **0.358 秒 PASS**，另用伪装于 `.temp` 的候选验证其不会被采纳。系统非精确 Python 在创建环境前被拒绝，验证通过。

脱敏机器可读结果见 `results/deployment/python_install_acceptance.json`。完整私有日志位于原工作区 `deployment/.validation/w6-python-final/`（失败）及 `deployment/.validation/w6-python-direct-final/`（成功）。这是同一 Unix 用户的新目录/缓存，不是新 OS 账号；不据此保证任意代理网络均可下载。当前没有发布或测试离线 Python bundle；备用直接 uv 命令、预置解释器方式和源码计划见 `cpu_install.md`。

## 6. 结论

此前 W6 隔离发布副本的权重校验、三套精确 Python 环境、初始化、HTTP smoke、重启/停止等证据仍成立；它们不是本轮全新 Python 下载或最终完整 GUI 验收的通过证据。本轮 Python 下载在直连隔离条件下通过，默认代理路径失败；修正私有验收脚本的隐藏页签/标签断言后，Firefox 原生 GUI DOM 16/16 PASS；整体视觉复核未完成，见 `results/deployment/browser_acceptance_summary.json`。后续 W6.9 已从真实远程 GitHub clone 在全新目录完成安装、`check_env.sh`、真实 HTTP smoke、Firefox GUI 与清理并 **PASS**，见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md)；本页 W6.1 历史结果仍保持独立。