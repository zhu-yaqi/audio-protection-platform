# W6.9 真实 GitHub 远程 Clone 验收流程（待首次 push 后执行）

**当前状态：仓库已由用户创建为 Public，本地首次 commit 已完成；尚未执行 GitHub push，因此 W6.9 尚未执行。** 只有用户完成首次 push 后，才由 Coding Agent 或用户在全新目录执行本流程。不要复用发布目录中的 `.venv`、`.pythons`、`.wheelhouse`、`.runtime` 或账号密钥。

## 1. 前置条件

1. 用户已按 [github_publish_guide.md](github_publish_guide.md) 将本地 commit 推送到 <https://github.com/zhu-yaqi/audio-protection-platform>，并确认 Public 仓库不含权重、权重 ZIP、wheelhouse、`.runtime`、venv、真实密码/密钥。
2. 远程 repo HEAD 对应 W6.3 首次提交；记录 commit ID 与 tag `v1.0`（若已推送）。
3. 权重包 `audio-protection-weights-v1.0.zip` 由用户从百度网盘分享下载或提供本地路径；SHA256 应为 `0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883`。
4. 准备 Linux x86_64 Ubuntu 22.04 CPU 机器；如需离线安装，需另外准备可信的精确 CPython 3.11.9/3.10.22 与已解压 wheelhouse（wheelhouse 仍暂缓公开，可使用已获准使用的本地副本）。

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

记录：远程 URL、commit ID、tag（若存在）、clone 时间、机器/OS、Python 版本、权重包 SHA256。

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
bash scripts/setup_cpu.sh --port 8124 --cores 4   # 或加 --offline --wheelhouse /path/to/wheelhouse
bash scripts/check_env.sh
```

3. 启动、真实 HTTP smoke、停止（另一个终端执行 smoke）：

```bash
bash scripts/start.sh
# 另一个终端：
bash scripts/smoke_test.sh
bash scripts/stop.sh
```

4. 浏览器登录与核心功能验证（如课程要求完整 GUI）：按 README 从 `deployment/.runtime/local_credentials.txt` 私密读取账号，验证 APC 签名/正确验证/错误验证、Official/CV 编解码、下载、案例、登出；不要公开密码或密钥。

## 4. 通过标准与证据

必须保存脱敏记录：

- 远程仓库 URL、commit ID/tag、`git status --short`；
- 发布清单校验输出、权重包 SHA256、`install_weights.sh --check-installed` 输出；
- `check_env.sh` 通过结果、三套 venv 的精确 Python 版本与独立 `sys.prefix`；
- `smoke_test.sh` 报告中的 APC 成功/失败分支、Official/CV 的 BER/Exact/SNR/PESQ、实际耗时、`status`；
- 服务启停、端口监听与清理证据（确认仅回环、停止后无监听）；
- 无 `.runtime`/venv/权重/密钥进入 Git 的检查记录；
- 敏感信息扫描与失败记录（若失败，如实保留）。

W6.9 通过前不得写成“远程 clone 已验收通过”。若 clone 后发现问题，只修发布文档/脚本或报告阻塞，不回退/替换原始算法与权重，也不为获得通过结果修改阈值。不要在 ECS 上为了 W6.9 重新部署 W6。
