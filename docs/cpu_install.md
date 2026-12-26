# 助教 CPU 快速安装与运行说明

本说明对应仓库根目录 `scripts/` 下的入口脚本。目标环境是 **Ubuntu 22.04 LTS x86_64、仅 CPU**；推荐 4 vCPU / 8 GiB RAM，最低 2 vCPU / 8 GiB RAM。无需 GPU、无需重训、无需华为云账号。

## 1. 系统前置条件

Ubuntu 22.04 新机管理员先准备编译和音频运行库（以下命令需管理员自行审阅执行，发布包不会自动 sudo/apt）：

```bash
sudo apt-get update
sudo apt-get install --no-install-recommends \
  build-essential gcc make pkg-config xz-utils ca-certificates git unzip \
  libssl-dev zlib1g-dev libbz2-dev libreadline-dev libsqlite3-dev libffi-dev \
  liblzma-dev libncurses-dev uuid-dev libsndfile1 libsndfile1-dev
# 可选：非 WAV 音频解码回退
# sudo apt-get install --no-install-recommends ffmpeg
```

磁盘至少保留 8 GiB（环境安装、wheelhouse 下载缓存和运行结果；实际大小以 `du -sh .venv .wheelhouse APC/.venv WavMark/.venv deployment/.runtime` 为准）。运行内存建议 8 GiB。

## 2. 精确 Python 的安装方式

本项目锁定精确补丁版本，**不会放宽校验**：

| 角色 | Python | 目录 |
|---|---|---|
| Gateway | 3.11.9 | `deployment/.venv` |
| APC | 3.11.9 | `APC/.venv` |
| WavMark | 3.10.22 | `WavMark/.venv` |

三套环境必须独立，不复制实验室 Conda/venv，也不使用系统 Python 的 site-packages。

### 方式 A（推荐）：`scripts/install_python.sh` 自动安装独立 CPython

脚本使用 `uv` 将独立构建安装到仓库 `.pythons/`（已被 `.gitignore` 忽略），不替换 `/usr/bin/python3`：

```bash
# 如尚未安装 uv，按 https://docs.astral.sh/uv/ 的官方说明在用户态安装
bash scripts/install_python.sh
```

脚本按精确版本调用 `uv python install --install-dir .pythons --no-bin 3.11.9 3.10.22`。uv 会从其支持的独立 Python 构建源获取 CPython。脚本设置 HTTP read timeout 默认为 120 秒、HTTP 重试次数默认为 5（官方文档未明确这是读间隔还是整段响应时限）；可通过 `UV_HTTP_TIMEOUT`（秒）和 `UV_HTTP_RETRIES` 覆盖，例如：

```bash
UV_HTTP_TIMEOUT=180 UV_HTTP_RETRIES=8 bash scripts/install_python.sh
```

这不是整个安装的总时限；下载速度、服务端和磁盘会影响总耗时。网络中断时记录错误并在网络恢复后重跑同一命令；uv 管理的已安装版本会复用，失败的临时下载可重新获取。不要为了绕过失败而改用近似 Python 版本。本轮全新 wrapper 在直连、新缓存条件下 9.592 秒通过；继承代理路径的一次尝试 1,777 秒仍停滞而终止。详见 `clean_install_test_report.md` 第 5 节与 `results/deployment/python_install_acceptance.json`。这不是对所有网络的保证。

如果组织网络不要求代理且允许直连，可仅对该次命令移除 `HTTPS_PROXY/HTTP_PROXY/ALL_PROXY` 及小写同名变量，操作形式见验收报告。不要修改系统代理或绕过组织网络要求。`UV_HTTP_TIMEOUT`/`UV_HTTP_RETRIES` 的依据为 [uv 环境变量参考](https://docs.astral.sh/uv/reference/environment/)；本轮使用 uv 0.13.7。

### 方式 B：直接使用 uv 的备用命令

当 wrapper 不可用时，可直接在仓库根目录运行相同精确安装命令。先确认 `uv --version`，然后：

```bash
mkdir -p .pythons
UV_HTTP_TIMEOUT=120 UV_HTTP_RETRIES=5 \
  uv python install --install-dir "$PWD/.pythons" --no-bin 3.11.9 3.10.22
```

安装后 `scripts/setup_cpu.sh` 会从 `.pythons/` 查找精确版本。该命令不会替换系统 Python。

### 方式 C：显式指定已有精确解释器（包括离线准备）

若管理员从可信渠道准备好了两个可运行的解释器，直接传入绝对路径。脚本会核对版本，任何非精确版本均在创建环境前被拒绝；自动发现不采用 uv 的 `.temp` 未完成下载目录：

```bash
bash scripts/setup_cpu.sh \
  --py311 /path/to/cpython-3.11.9/bin/python3.11 \
  --py310 /path/to/cpython-3.10.22/bin/python3.10
```

也可设置 `PY311_BIN` / `PY310_BIN` 环境变量。离线时还需已解压的 wheelhouse 并传入 `--offline --wheelhouse DIR`。发布 wheelhouse 不含 CPython；本项目目前没有经过来源/哈希审核并可再分发的离线 Python bundle，因此必须由用户/管理员预置这两个精确解释器。不要把 venv、Conda 环境或本机 `.pythons` 目录直接复制到另一台机器。

### 离线 CPython 制品评估

uv 帮助说明 `--mirror` 可指向按上游版本路径组织的 `file://` 镜像，因此“在联网机器保存官方原始构建归档，再在离线机器用本地镜像安装”是可评估的方案；它不是复制已安装的 `.pythons`、venv 或 Conda 环境。本轮没有制作、认证或测试这样的镜像包。

发布前仍需固定每个原始归档的上游 URL/build ID/SHA256、Linux 架构/glibc 条件及所需 uv 版本，保留 CPython PSF 与所有 bundled components 许可/NOTICE，并核对对应源码义务。本轮安装树可见 CPython LICENSE 和 pip/setuptools 等第三方许可，但未对完整构建归档做逐组件再分发审计。因此没有宣称某个离线 Python bundle 已合法可用；离线快速开始要求管理员预置可信精确解释器。CPython 3.10.22 源码/独立构建的备用流程也必须继续精确版本校验。

### 方式 D：从 python.org 源码构建（仅打印计划）

`deployment/scripts/cloud_python_plan.py` 只打印用户态构建命令，不下载、不安装、不会修改系统：

```bash
python3 deployment/scripts/cloud_python_plan.py --version 3.11.9 \
  --archive /path/Python-3.11.9.tar.xz --sha256 <经独立认证的64位SHA256> \
  --prefix "$HOME/opt/cpython-3.11.9" --build-dir "$HOME/build/cpython-3.11.9" --jobs 2
```

发布包不编造官方归档摘要；请从可信发布渠道认证后再执行。

## 3. 安装模型权重

模型权重不进入 Git。先准备 `audio-protection-weights-v1.0.zip`（README 已填用户提供的百度网盘分享链接/提取码；本 Agent 未联网验证下载内容与授权），然后：

```bash
bash scripts/install_weights.sh /path/to/audio-protection-weights-v1.0.zip
bash scripts/install_weights.sh --check-installed
```

脚本会检查压缩包 SHA256、成员路径、每个权重的大小和 SHA256，并拒绝覆盖已存在但校验不一致的目标。权重安装到：

- `WavMark/checkpoints/step59000_snr39.99_pesq4.35_BERP_none0.30_mean1.81_std1.81.model.pkl`
- `WavMark/checkpoints/wavmark_cv_step_069350.pt`

## 4. 一键创建环境与初始化

```bash
bash scripts/setup_cpu.sh
```

默认行为：

1. 在 `.pythons/` 查找精确 CPython；找不到且联网允许时调用 `scripts/install_python.sh`。
2. 检查权重安装状态；缺失则停止并提示先运行 `install_weights.sh`。
3. 若 `.wheelhouse` 不存在，调用 `scripts/prepare_wheelhouse.sh` 从 PyPI 与 PyTorch CPU 索引下载离线 wheel，并构建 `apcaw`、`wavmark` 与 PESQ 的二进制 wheel。
4. 调用已有 `deployment/scripts/cloud_setup.py` 在 `deployment/.venv`、`APC/.venv`、`WavMark/.venv` 创建全新独立环境并离线安装锁定版本，执行 `pip check`。
5. 调用 `cloud_configure.py` 生成 `deployment/config/app.cloud.local.json`（仅回环、关闭 API docs、并发各 1；2 核 APC 1/WavMark 2 线程，4 核 APC 2/WavMark 4 线程）。
6. 调用 `cloud_validate.py` 校验 Python、版本锁、CPU torch、bundled 源码来源、权重 SHA 与 CV step 69350。
7. 调用 `cloud_init.py` 安全生成新 APC Ed25519 密钥、会话密钥以及 admin/teacher 账号；不打印密码。

常用选项：

- `--cores 2|4`、`--port 8000`：生成不同的线程/端口配置。
- `--offline`：禁止任何下载；要求已提供精确 Python 与 `--wheelhouse`。
- `--wheelhouse DIR`：使用提前下载/解包的 wheelhouse。可选制品 `audio-protection-wheelhouse-cp310-cp311-linux-x86_64-v1.0.zip`（382,163,812 bytes，SHA256 `8312cb159aad4fa51fd2c23ed007846a7d97a16591bc894138a51e61df7ff15e`）解压后包含 `wheelhouse/` 目录；它不含 CPython，仍需精确解释器。

> 国内网络较慢时，可在用户 shell 中设置镜像后重试（本项目实际构建 wheelhouse 时验证过该组合）：
>
```bash
export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
export PYTORCH_CPU_FIND_LINKS=https://mirrors.aliyun.com/pytorch-wheels/cpu/
bash scripts/setup_cpu.sh
```
>
> 镜像属于供应链输入；正式部署应记录其完整性/来源并由管理员审核。

`setup_cpu.sh` 可重复运行：已由本工具建立且标记 ready 的三套 venv 会保留；同参数配置保持不变；已有账号/密钥不会重置。若端口被无关进程占用会提前报错，并提示使用 `--port`。若配置已经存在且要改端口：

```bash
bash scripts/stop.sh
mv deployment/config/app.cloud.local.json deployment/config/app.cloud.local.json.old
bash scripts/setup_cpu.sh --port 8001
```

## 5. 环境检查、启动与停止

```bash
bash scripts/check_env.sh
bash scripts/start.sh
bash scripts/status.sh
bash scripts/smoke_test.sh
bash scripts/stop.sh
```

- `start.sh` 复用 `cloud_run.py` 的 pidfd 生命周期管理，不按 PID 杀进程；启动后等待并检查 `/api/health`。
- 若本机 Python 不支持 `os.pidfd_open`/`signal.pidfd_send_signal`，后台启动/停止会安全拒绝；可改用 `bash scripts/start.sh --foreground`（Ctrl+C 停止）。
- `smoke_test.sh` 需要服务已启动，通过真实 HTTP 验证健康检查、鉴权、APC 签名/验证/失败分支、Official 与 WavMark-CV 嵌入/提取、下载、受保护静态资源、案例接口和 teacher 登录；输出私有 JSON 报告到 `deployment/.runtime/smoke-reports/`。
- 服务只监听 `127.0.0.1:8000`（或配置端口），浏览器访问 `http://127.0.0.1:8000/`。
- 初始账号密码仅在 `deployment/.runtime/local_credentials.txt`（0600）；不要在终端录屏、报告或聊天中展示；不要把 `.runtime` 提交到 Git。

## 6. 模型缺失/损坏时的行为

- `setup_cpu.sh`、`check_env.sh` 会校验两个权重 SHA256；缺失或不一致时失败并给出安装提示。
- `scripts/install_weights.sh` 不会覆盖校验不一致的已有文件。
- 运行中若权重文件被移走，`deployment` 的模型状态接口会报告不可用；worker 加载前检查路径并返回 `MODEL_UNAVAILABLE`（503），不会把缺模型伪装成成功。实际异常响应在 `clean_install_test_report.md` 中记录。

## 7. 已知限制

- 本仓库主要验证 Linux x86_64；不宣称 Windows 原生运行或 WSL2 已验证。
- `torch==2.5.1+cpu` 与所有依赖由 `cloud-*.lock.txt` 固定版本，但不是 wheel-hash 锁定；离线 wheelhouse 生成后请保存 `SHA256SUMS`/`wheelhouse_manifest.json`，供复核。
- 不同机器 CPU 与共享负载差异较大；不要用实验室耗时承诺云端 SLA。详细云端准备与未验证项见 [cloud_deployment.md](cloud_deployment.md)。
