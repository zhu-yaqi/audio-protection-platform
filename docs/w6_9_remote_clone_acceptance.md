# W6.9 真实 GitHub 远程 Clone 验收流程与执行记录

**当前状态：已于 2026-12-26 执行并 PASS。** 真实远程仓库 <https://github.com/zhu-yaqi/audio-protection-platform> 的 `main` 分支 `de79bd542ac3b44c3e9d319b64d36dc4b35a8523` 已在全新独立目录克隆、安装、检查、启动、smoke、Firefox GUI 与清理全部通过；验收时 `git ls-remote --tags` 未观察到 tag `v1.0`。完整证据见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md) 和 [w69_remote_clone_acceptance.json](../results/deployment/w69_remote_clone_acceptance.json)。本次验收只追加报告/JSON、同步文档并重建清单，形成的本地记录 commit 尚需用户 push。

以下流程保留作为可复现操作说明；后续若修改运行代码、安装脚本、权重或清单，应按本流程重新验收。不要复用发布目录中的 `.venv`、`.pythons`、`.wheelhouse`、`.runtime` 或账号密钥。

## 1. 前置条件（本次验收时均满足）

1. 用户已按 [github_publish_guide.md](github_publish_guide.md) 将 W6.3 首次 commit 推送到 <https://github.com/zhu-yaqi/audio-protection-platform>，并确认 Public 仓库不含权重、权重 ZIP、wheelhouse、`.runtime`、venv、真实密码/密钥。
2. 远程 repo HEAD 对应 W6.3 首次提交 `de79bd542ac3b44c3e9d319b64d36dc4b35a8523`；本次记录实际 commit ID，观察到 tag 为空。
3. 权重包 `audio-protection-weights-v1.0.zip` 由用户从百度网盘分享下载或提供本地路径；SHA256 应为 `0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`。本次使用工作区本地同哈希副本，**未验证网盘实际下载**。
4. 准备 Linux x86_64 Ubuntu 22.04 CPU 机器；如需离线安装，需另外准备可信的精确 CPython 3.11.9/3.10.22 与已解压 wheelhouse（wheelhouse 仍暂缓公开，可使用已获准使用的本地副本）。本次联网安装成功，未使用离线 wheelhouse。

## 2. 执行位置与隔离目录

在实验室 Ubuntu 终端以普通用户执行，不激活现有项目环境，不在原发布目录内操作：

```bash
WORK_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/audio-protection-w69.XXXXXX")"
cd "$WORK_ROOT"
git clone https://github.com/zhu-yaqi/audio-protection-platform.git audio-protection-platform
cd audio-protection-platform
git rev-parse HEAD
git log -1 --oneline
git status --short
```

本次实际结果：clone 退出码 0，分支 `main`，HEAD `de79bd542ac3b44c3e9d319b64d36dc4b35a8523`，工作树干净，Git 跟踪文件 214 个，symlink 0；清单 213 条记录（加清单自身 214 个文件）全部大小/SHA256 一致，无缺失或多列文件。验收目录因磁盘空间位于工作区外的独立目录，不复制原发布目录。

## 3. 按 README 安装与验证

1. 核对权重包哈希与发布清单：

```bash
sha256sum /absolute/path/audio-protection-weights-v1.0.zip
# 期望 0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883
python3 - <<'PY'
import csv, hashlib, pathlib
rows = list(csv.DictReader(open('RELEASE_MANIFEST.csv')))
for r in rows:
    p = pathlib.Path(r['path'])
    assert p.is_file() and p.stat().st_size == int(r['size_bytes'])
    assert hashlib.sha256(p.read_bytes()).hexdigest() == r['sha256']
print('manifest verified:', len(rows), 'files')
PY
```

2. 安装权重并创建三套独立环境：

```bash
bash scripts/install_weights.sh /absolute/path/audio-protection-weights-v1.0.zip
bash scripts/install_weights.sh --check-installed
bash scripts/install_python.sh          # 或向 setup_cpu.sh 显式传 --py311/--py310 绝对路径
bash scripts/setup_cpu.sh --port 18765 --cores 4   # 或加 --offline --wheelhouse /path/to/wheelhouse
bash scripts/check_env.sh
```

3. 启动、真实 HTTP smoke、停止（另一个终端执行 smoke）：

```bash
bash scripts/start.sh
# 另一个终端：
bash scripts/smoke_test.sh
bash scripts/stop.sh
```

4. 浏览器登录与核心功能验证：按 README 从 `deployment/.runtime/local_credentials.txt` 私密读取账号，验证 APC 签名/正确验证/错误验证、Official/CV 编解码、下载、案例、登出；不要公开密码或密钥。

## 4. 通过标准与证据

必须保存脱敏记录：

- 远程仓库 URL、commit ID/tag、`git status --short`；
- 发布清单校验输出、权重包 SHA256、`install_weights.sh --check-installed` 输出；
- `check_env.sh` 通过结果、三套 venv 的精确 Python 版本与独立 `sys.prefix`；
- `smoke_test.sh` 报告中的 APC 成功/失败分支、Official/CV 的 BER/Exact/SNR/PESQ、实际耗时、`status`；
- 服务启停、端口监听与清理证据（确认仅回环、停止后无监听）；
- 无 `.runtime`/venv/权重/密钥进入 Git 的检查记录；
- 敏感信息扫描与失败记录（若失败，如实保留）。

本次 W6.9 结果：远程 clone、精确 Python 安装、权重校验、联网三套环境、`check_env.sh`、真实 HTTP smoke（42.003 秒）、Firefox GUI 自动 DOM 16/16、真实下载、启停与清理均通过；未连接 ECS、未 push、未修改算法/权重/阈值。若后续验收发现问题，只修发布文档/脚本或报告阻塞，不回退/替换原始算法与权重，也不为获得通过结果修改阈值。不要在 ECS 上为了 W6.9 重新部署 W6。
