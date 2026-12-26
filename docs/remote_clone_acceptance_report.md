# W6.9 最终远程 GitHub 克隆复现验收报告

**验收日期：**2026-12-26  
**验收结论：PASS**（真实远程克隆、全新安装、环境检查、启动、真实 HTTP smoke、Firefox GUI 核心功能、下载、停止与清理均通过；未修改任何算法、权重、阈值或历史结果）

机器可读摘要：[results/deployment/w69_remote_clone_acceptance.json](../results/deployment/w69_remote_clone_acceptance.json)。本次验收使用的私有原始目录保留在发布仓库之外，不包含私钥、密码、venv 或原始截图进入 Git。

## 1. 范围与保护边界

- 本次验收在实验室 Linux x86_64 CPU 服务器上的**全新独立目录**执行，使用真实 GitHub 远程仓库，不复制原发布目录冒充 clone。
- 未复用原发布目录的三套 `.venv`、`.pythons`、`.wheelhouse` 或 `.runtime`；未修改 APC/WavMark 原始算法、模型权重、阈值、PESQ 实现或历史实验结果。
- 未重新训练、未连接或修改华为云 ECS、未重新部署 W6、未执行 GitHub push、未使用 GitHub Token/账号、未上传百度网盘或其他制品。
- W4 云端证据与 W6.1 本地隔离验收保持独立，均未被本次结果覆盖或改写。

## 2. 真实远程仓库与克隆结果

| 项目 | 实际结果 |
|---|---|
| GitHub 仓库页面 | <https://github.com/zhu-yaqi/audio-protection-platform>（Public） |
| Clone URL | `https://github.com/zhu-yaqi/audio-protection-platform.git` |
| Clone 命令 | `git clone https://github.com/zhu-yaqi/audio-protection-platform.git audio-protection-platform` |
| Clone 退出码 | **0** |
| 分支 | `main` |
| 实际远程 commit | `de79bd542ac3b44c3e9d319b64d36dc4b35a8523` |
| Commit 标题 | `Prepare APC + WavMark course release (W6.3)` |
| 远程 tag | 无（`git ls-remote --tags` 为空，未观察到 `v1.0`） |
| `git status --short` | 空（工作树干净） |
| 跟踪文件 | **214** 个 Git 跟踪文件 |
| Symlink | 0 |
| `RELEASE_MANIFEST.csv` 条目 | **213** 条文件记录（加清单自身共 214 个文件） |
| 清单总字节 | **14,514,753 bytes** |
| 清单 SHA256 | `db863711319a36245e1175b85a1772b72bb245f4d8a36a76bddff1c76b20e23a` |

清单逐项复核结果：缺失文件 **0**、大小不一致 **0**、SHA256 不一致 **0**、未列入清单的多余文件 **0**；结果 **PASS**。远程仓库为 Public，克隆与读取不需要用户凭据。

## 3. 验收机器与工具

- 系统：Ubuntu 22.04.5 LTS，Linux `5.15.0-203-generic`，`x86_64` CPU（共享实验室服务器；单次耗时受共享负载影响）。
- 工具：Git `2.34.1`、uv `0.13.7`、Mozilla Firefox `162.0`（headless）、geckodriver `0.37.1`。
- 验收端口：仅回环 `127.0.0.1:18765`（空闲端口）；未影响现有服务。
- 系统未安装 `ffmpeg`，`check_env.sh` 给出可选 WARN；WAV/PCM16 路径不受影响。

## 4. 模拟助教安装

### 4.1 精确 Python 安装

执行 README 的 `bash scripts/install_python.sh`，把精确 CPython 安装到全新克隆的 `.pythons/`，不替换系统 Python。

- **尝试 1（继承代理环境）：**`uv` 反复重试下载、约 10 分钟未完成，被验收操作者终止；不记为成功。
- **尝试 2（仅在本次命令中移除 `HTTP_PROXY/HTTPS_PROXY/ALL_PROXY` 及小写变量，直接联网）：****exit 0，13 秒**，成功安装 CPython **3.11.9** 与 **3.10.22** 到 `.pythons/`，均从完成安装路径发现，不来自 `.temp`。

### 4.2 权重文件校验与安装

权重来源为工作区中的本地副本 `audio-protection-weights-v1.0.zip`（未在本次验收中从百度网盘重新下载；网盘下载可用性与授权仍待用户确认）：

- 输入核对说明：W6.9 任务文本“预期 SHA256”处列出的 `de79bd542ac3b44c3e9d319b64d36dc4b35a8523` 是 40 位 Git commit ID（与远程 `main` commit 一致），不是权重压缩包的 64 位 SHA256；权重包实际按 README/发布清单中的 `0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883` 进行校验。
- 大小：**41,359,714 bytes**；SHA256：`0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`（与 README 一致）。
- `bash scripts/install_weights.sh <local-archive>`：**exit 0**。
- `bash scripts/install_weights.sh --check-installed`：**exit 0**。
- Official WavMark：10,019,039 bytes，SHA256 `7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144`。
- WavMark-CV Final step 69350：34,912,130 bytes，SHA256 `6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249`。

### 4.3 联网创建三套全新环境

按 README 使用联网 `setup_cpu.sh`，未使用本地预构建 wheelhouse，也未进入 `--offline` 模式。

- **尝试 1（默认 PyPI/PyTorch CPU 索引直连）：**下载速度约 0.1 MB/s（`llvmlite` 未完成），验收操作者因过慢终止；不记为成功。
- **尝试 2（使用 `docs/cpu_install.md` 文档列出的国内镜像）：**仅对本次命令设置 `PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple`、`PYTORCH_CPU_FIND_LINKS=https://mirrors.aliyun.com/pytorch-wheels/cpu/` 并移除代理变量，执行：
  ```bash
  bash scripts/setup_cpu.sh --port 18765
  ```
  **exit 0，175 秒**。在线生成全新 `.wheelhouse`（68 个 wheel，372 MiB），创建三套全新独立环境：
  - `deployment/.venv`：Python 3.11.9；
  - `APC/.venv`：Python 3.11.9；
  - `WavMark/.venv`：Python 3.10.22；
  - 三套 `pip check` 均为 `No broken requirements found.`；
  - WavMark 环境 `torch==2.5.1+cpu`，`cuda_available=False`；
  - 配置生成、模型哈希校验、初始化安全通过；终端未打印账号密码或私钥。

> 本次 W6.9 验证的是**联网安装成功**（使用文档列出的镜像加速）；离线安装未在 W6.9 重跑，历史 W6.1 离线验收记录保持不变。

### 4.4 环境检查

`bash scripts/check_env.sh`：**exit 0，5 秒，`Environment check PASSED`**。精确 Python、三套依赖锁、两权重、pidfd 控制 Python、配置与完整初始化校验均通过；仅出现可选的 `ffmpeg` 缺失 WARN。

## 5. 服务、真实 HTTP Smoke 与停止

- `bash scripts/start.sh`：**exit 0，7 秒**；`/api/health` 返回 `status=ok`、`service=unified-audio-content-protection`；`status.sh` 显示 `running (managed loopback gateway)` 与 `health: ok`。
- `bash scripts/stop.sh`：**exit 0**；服务停止后端口 `18765` 连接失败（结果 111，无监听）。

### 5.1 `smoke_test.sh` 实际结果

退出码 **0**，耗时 **42.003 秒**，`status=pass`，`algorithm_roundtrip_status=exact`，全部检查通过：

| 检查项 | 实测结果 |
|---|---|
| 公开/受保护路由 | 未登录 API 401；`/api/docs` 404；直接静态资源 404 |
| admin 登录与模型状态 | 登录成功；Official 与 WavMark-CV 均可用 |
| APC 签名/正确验证/错误验证 | 签名 0.494 s，验证 0.409 s；未签名原音 1.162 s，`verified=false`、`SIGNATURE_INVALID` |
| Official WavMark（LibriSpeech 演示音） | encode 12.981 s，decode 7.206 s；BER **0.0%**，Exact **true**，`decode_status=ok`，7 段嵌入/0 skip，SNR **33.9458 dB**，PESQ **4.0079** |
| WavMark-CV Final step 69350 | encode 10.829 s，decode 8.472 s；BER **0.0%**，Exact **true**，`decode_status=ok`，6 段嵌入/1 skip，SNR **26.6496 dB**，PESQ **2.3195** |
| 案例与受保护资源 | 22 条来源；案例图片 128,502 bytes；示例音频 256,684 bytes |
| teacher 与登出 | teacher 登录访问成功；登出后产物返回 401 |

## 6. 真实 Firefox GUI 验收

复用 W6.1 最终原生 WebDriver harness，仅在新验收目录的临时副本中把回环端口从 `8123` 适配为 `18765`，未改动发布仓库代码，也未使用页面状态注入触发业务功能。harness 自行调用 `start.sh` 启动服务并调用 `stop.sh` 停止服务。

- 浏览器：Firefox `162.0` headless，geckodriver `0.37.1`，窗口 1440×1000。
- **自动 DOM 验收：16/16 点 PASS**，总耗时 83.32 秒（外层命令 84 秒，exit 0），captured **50 张截图**。
- 通过点：登录页、admin 登录/首页、APC 签名、APC 正确验证、APC 未签名拒绝、Official 编码、Official 浏览器下载、Official 解码、WavMark-CV 编码、WavMark-CV 浏览器下载、WavMark-CV 解码、案例页、admin 登出、teacher 登录、teacher 案例页、teacher 最终登出。

GUI 实测核心结果：

| 功能 | GUI 实测结果 |
|---|---|
| APC 签名 | 408 ms，`verified=true`、`signature=valid`，提取消息一致 |
| APC 正确验证 | 318 ms，`verified=true` |
| APC 未签名验证 | 1.07 s，`verified=false`、`SIGNATURE_INVALID` |
| Official 编码 | 13.38 s；BER **0.00%**、Exact **100.0%**、SNR **33.95 dB**、PESQ **4.008**；7 段/0 skip |
| Official 解码 | 8.66 s；`decode: ok`、`watermark_detected=true`、BER **0.00%**、Exact **100.0%** |
| WavMark-CV 编码 | 10.95 s；BER **0.00%**、Exact **100.0%**、SNR **26.65 dB**、PESQ **2.320**；6 段/1 skip |
| WavMark-CV 解码 | 8.79 s；`decode: ok`、`watermark_detected=true`、BER **0.00%**、Exact **100.0%** |
| 浏览器真实下载 | Official 与 CV 各保存 256,684 bytes WAV，RIFF/WAVE 头有效；SHA256 分别为 `79172245…120c6` 与 `1ebae243…155cb` |
| 案例页面 | APC/WavMark 真实数据表与案例内容正常显示 |
| 清理 | `stop.sh` 返回 0；端口 18765 无监听；geckodriver 返回 0；无残留验收进程 |

**视觉复核说明：**Agent 抽样查看了 6 张关键截图（admin 首页、CV 编码表单、APC 签名结果、Official 编码结果、CV 解码结果、案例页），页面渲染正常、状态/指标/控件与案例内容可见，无明显布局失败。未对全部 50 张截图做逐张视觉 gate；W6.1 历史 `browser_acceptance_summary.json` 的 `visual_gate=INCOMPLETE` 原样保留，不改写历史记录。

## 7. 核对结论与未验证边界

| 项目 | 状态 |
|---|---|
| GitHub 远程可访问与真实 clone | **PASS** |
| 克隆 commit/清单/文件完整性 | **PASS** |
| 精确 Python 3.11.9 / 3.10.22 安装 | **PASS**（直连移除代理后 13 秒） |
| 权重校验与安装 | **PASS**（使用本地同哈希副本） |
| 联网创建三套新奇环境 | **PASS**（使用文档列出的镜像，175 秒） |
| `check_env.sh` | **PASS** |
| `start.sh` / 健康检查 | **PASS** |
| 真实 HTTP smoke（APC / Official / CV / 案例 / 权限） | **PASS**（42.003 秒） |
| 真实 Firefox GUI 核心功能与下载 | **PASS**（自动 DOM 16/16；抽样视觉检查 6 张） |
| 服务停止与残留清理 | **PASS**（无监听、无残留进程） |
| 百度网盘下载可用性与再分发授权 | **未验证（用户待确认）** |
| 离线安装 | **W6.9 未执行**（W6.1 离线记录保持独立） |
| W6 在 ECS 部署 | **未执行且不要求**（W4 云端证据保持独立） |

**未验证/限制：**

1. 本次没有登录百度网盘或重新下载权重，不能以本地权重包证明网盘分享可下载；用户需自行确认链接、提取码、文件哈希与授权。
2. 继承代理下 `uv` 下载停滞、默认 PyPI 直连过慢；成功路径为按文档移除代理直连 Python + 使用文档列出的国内镜像下载 wheel。其他助教网络环境可能需按 `docs/cpu_install.md` 调整。
3. W6.9 未重跑离线 wheelhouse 安装路径，也没有使用本地预构建 wheelhouse；W6.1 离线结果不因此改变。
4. 未验证 30 秒音频、并发排队、长稳/压测、Windows/WSL2、移动端或其他浏览器；未重新训练或重跑论文全量实验。
5. 系统无 `ffmpeg`，只验证 WAV/PCM16 路径；耗时是共享 CPU 服务器单次观察，不作为性能保证。
6. W4 华为云是另一版本的真实云端记录，W6 未部署 ECS；不要将 W6.9 本机结果写成云端结果。

## 8. 最终提交状态

- W6.9 验收已 **PASS**；助教在可访问 GitHub、已安装系统构建依赖并具备 `uv`/联网或可信精确 Python、且能从网盘取得权重的前提下，可以按 README 快速开始完成安装和运行。
- 本报告、机器可读 JSON、文档同步与重新生成的 `RELEASE_MANIFEST.csv` 已由一次本地 Git commit 记录（commit ID 由最终交付报告给出，不写回仓库以避免自引用）；该提交只新增验收记录/更新文档与清单，不修改运行代码、算法或权重。用户需要将该本地 commit 推送到 GitHub。
- 用户剩余动作：推送 W6.9 文档 commit、自行确认网盘下载/哈希/授权、在课程平台提交仓库与网盘链接。不需要重新部署 ECS，不需要 PPT/答辩材料。
