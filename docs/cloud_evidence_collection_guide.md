# 华为云只读证据采集与补证指南（W6.2 初学者版）

本指南用于**收集已经发生的状态或补齐缺失证据**，不是重新部署，也不修改现有华为云 ECS。用户已确认：北京四区域 ECS 已购买并成功 SSH 登录（`audio-protection-ecs`，4 vCPU / 8 GB / 80 GB，Ubuntu 22.04.5 LTS，EIP/SSH key 已配，387 元由代金券抵扣）。用户已提供 2026-12-25 华为云 **W4 版本**真实运行与 SSH 隧道访问的文字/截图记录；用户说明真实截图已在另一支持图像输入的 ChatGPT 对话中查看，但截图图片文件尚未同步到本工作区，本工作区未独立视觉复核；**W6 发布版尚未部署到 ECS**，助手未连接 ECS。W4 结果与 W4/W6 差异见 [cloud_w4_acceptance_report.md](cloud_w4_acceptance_report.md)。

先弄清你正在哪个机器、哪个终端，再执行对应小节。**不要把下面命令输出中的完整目录名、用户名、EIP、SSH 私钥路径、密码、Token、Session Secret、cookie、账号文件或配置内容提交给他人。** 提交证据前先在本机阅读并遮盖敏感字段。

## 1. 先认清四个终端

| 位置 | 你看到的样子 | 能做什么 | 不能做什么 |
|---|---|---|---|
| **Windows 本地终端** | Windows Terminal / PowerShell，提示符通常以 `PS C:\...>` 开头 | 查看本机文件、计算本地文件 SHA256、打开华为云网页控制台；记下本地证据 | 不要在这里直接运行 `bash scripts/...`（Windows 原生未验证）；不要把它当成 Ubuntu 服务器 |
| **实验室服务器终端** | Ubuntu 登录终端，提示符形如 `user@host:~$` | 在实验室已有仓库中运行只读检查、查看本地 manifest | 这不是华为云 ECS；不要把实验室结果写成云端结果 |
| **华为云 ECS 终端** | 你已成功登录的 SSH 会话，Ubuntu shell；普通用户常见 `...$`，root 常见 `... #` | 在 ECS 上运行下面的只读系统、版本、端口、回环健康检查 | 本指南不要求重新部署；不要用 root 运行应用，不要改配置、重启、安装或开放端口 |
| **华为云网页控制台** | Windows 本地浏览器里的华为云页面 | 查看实例规格、状态并截取脱敏截图 | 不要点重启、重置、变更配置、删除或安全组修改 |

**如何确认当前用户类型（Linux 终端）：**

```bash
if [ "$(id -u)" -eq 0 ]; then
  echo "user_type=root"
else
  echo "user_type=ordinary"
fi
```

- 预期输出：`user_type=root` 或 `user_type=ordinary`。
- `root` 提示通常以 `#` 结尾，但不要只看提示符；以上命令给出确定结果。
- 如果结果是 `root`：只做只读系统信息/端口/服务状态检查，**不要读取 `.runtime` 私有文件，不要运行 `setup_cpu.sh`、`start.sh`、`stop.sh`、`smoke_test.sh`**。应用应由普通服务用户运行；需要应用侧证据时，请由部署负责人以普通用户提供。不要为了采证执行 `su`、`sudo -i`、改权限、创建用户或改系统配置。
- 如果结果是 `ordinary`：也不要运行 `sudo`、安装、启动或停止服务；本指南仍是只读采集。

**Windows 原生、实验室 Ubuntu 和 ECS Ubuntu 是不同位置。** WSL2 和 Windows 原生运行本项目未在 W6/W6.1 验证；不要用 WSL 结果冒充 Ubuntu 服务器验收。

## 2. 采证前必须遵守的规则

1. 每项证据记录：日期/时区、机器（Windows 本机 / 实验室服务器 / ECS）、终端（PowerShell / Ubuntu shell / 浏览器控制台）、当前用户类型、目录类别、部署版本、命令和实际输出/退出结果。
2. 目录只写“发布目录根”等类别；**不要把含用户名的完整路径、主机提示符、EIP、SSH 用户名/主机组合、私钥文件名/路径写进报告或截图**。
3. 不运行会改变状态或产生业务数据的命令：不要运行 `setup_cpu.sh`、`cloud_configure.py`、`cloud_init.py`、`cloud_validate.py`、`start.sh`、`stop.sh`、`status.sh`、`smoke_test.sh`、`systemctl start/restart/enable`、`sudo apt` 或 `unzip` 覆盖现有目录。
   - `status.sh` 可能创建/调整 runtime lock 或权限，不属于严格只读。
   - `smoke_test.sh` 会真实处理音频并创建产物，不是只读；**本指南不要求在 ECS 上运行它**。
4. 不执行 `env`、`printenv`、`ps auxww`、`cat` 私有配置、`cat` 账号/密钥、`curl -v`、完整 `journalctl`、`sudo nginx -t`。这些命令可能显示秘密、私钥路径、完整配置或用户信息。
5. 发现异常只记录事实，不自行修复。尤其是：不要为了看到 200 而启动服务、改端口、关闭 HTTPS/Cookie 安全设置或修改防火墙。
6. 先解决授权再分享任何权重、wheelhouse 或其他制品；本指南不涉及上传或再分发。

## 3. 第一步：在 Windows 本地查看华为云控制台

**位置：** Windows 本地浏览器（不是 SSH 终端，也不是实验室终端）。

1. 用自己的账号登录华为云控制台，打开北京四区域的 ECS 实例页面，只查看已存在的 `audio-protection-ecs`。
2. 确认页面上可见的区域、实例规格（4 vCPU / 8 GB）、系统盘（80 GB）、操作系统（Ubuntu 22.04.5 LTS）和实例当前状态。
3. 只截取必要区域；**发布前遮盖 EIP、账号标识、实例 ID 等不必要字段**。不要点击重启、重置、变更、删除。
4. 记录你看到的实际状态。如果控制台没有显示某一项，写“控制台未显示/未核实”，不要猜测。

**预期结果：** 与你确认的规格/OS 相符，或显示实际差异。费用 387 元/代金券如没有已脱敏的付款记录，报告写“用户确认”，不要伪造账单截图。

**故障排查：**

- 看不到实例：确认自己登录的是购买实例的账号/区域；不要购买新 ECS、不要重置密码或删除实例。
- 页面提示权限不足：记录“无控制台访问权限”，交由账号所有者处理。
- 控制台显示状态异常：只记录状态，交给云主机负责人，不在本指南中修改。

## 4. 第二步：Windows 本地 PowerShell 只读记录

**位置：** Windows 本地终端（PowerShell）。PowerShell 不能直接运行本项目的 Ubuntu `bash` 脚本。

把下面命令中的 `C:\Users\<你的用户名>\audio-protection-platform` 换成你自己本机已有的发布目录；不改文件，不带入密码。

```powershell
$Release = 'C:\Users\<你的用户名>\audio-protection-platform'
Get-Date -Format o
Test-Path (Join-Path $Release 'RELEASE_MANIFEST.csv')
Get-FileHash -Algorithm SHA256 (Join-Path $Release 'RELEASE_MANIFEST.csv')
```

- 用途：记录本地时间、确认本地有发布清单、取得本机清单 SHA256，之后可与 ECS 上同一文件的哈希比较（哈希本身不是版本证明）。
- 预期输出：日期时间；`True`；一行 `Algorithm : SHA256` 和 64 位十六进制 `Hash`。如果路径不同，只改 `$Release`，不要复制一个未确认路径到报告。
- 如果没有 `RELEASE_MANIFEST.csv`：输出 `False` 和错误；记录“本机没有该清单”，不要凭文件名猜哈希。可能你本机目录是旧版或还没有解压完整发布包。

如果需要从 Windows 打开 SSH 会话，使用你已经成功登录过的客户端或命令；命令模板如下（尖括号为占位符，**不要把真实值写进证据**）：

```powershell
ssh -p <SSH端口，常见22> <SSH用户名>@<ECS公网IP>
```

SSH 连接命令、EIP 和密钥路径只留在你的终端历史中，不要复制到报告或截图。若连接失败，按第 7 节处理；不要修改安全组或重置密钥来“绕过”失败。

## 5. 第三步：实验室服务器 Ubuntu 终端（可选）

**位置：** 实验室服务器的 Ubuntu 登录终端（不是 Windows，也不是华为云 ECS）。只有你确实从实验室服务器取得发布副本时才需要做这一节。

```bash
date -Is
uname -s -m
if [ "$(id -u)" -eq 0 ]; then echo "user_type=root"; else echo "user_type=ordinary"; fi
test -f RELEASE_MANIFEST.csv && sha256sum RELEASE_MANIFEST.csv || printf 'missing RELEASE_MANIFEST.csv\n'
```

- 预期输出：ISO 时间、`Linux x86_64`、`user_type=ordinary` 或 `user_type=root`，以及 64 位 SHA256 或缺失提示。
- 若当前是 root，不运行本项目的安装/启动脚本；仅记录这组只读输出。
- 如果 `RELEASE_MANIFEST.csv` 不存在，记录“实验室目录不是完整发布根目录/版本未核实”，不要创建或覆盖文件。
- 实验室服务器的结果只能说明本地仓库/副本；**不能当作 ECS 上的运行证据**。

## 6. 第四步：华为云 ECS 终端只读检查

**位置：** 你已经成功 SSH 登录的华为云 ECS Ubuntu 会话。先确认当前机器和用户类型，再进入实际部署目录。不要根据猜测直接 `cd /opt/...`；使用你或部署记录中已经确认的发布目录。

### 6.1 系统与用户类型

在 ECS 的 SSH 终端执行：

```bash
date -Is
uname -s -m
nproc
awk '/MemTotal/ {printf "MemTotal_kB=%s\n", $2}' /proc/meminfo
df -h /
grep -E '^(NAME|VERSION_ID|PRETTY_NAME)=' /etc/os-release
if [ "$(id -u)" -eq 0 ]; then echo "user_type=root"; else echo "user_type=ordinary"; fi
```

- 预期：Ubuntu 22.04、`x86_64`、约 4 CPU、约 8 GB 内存、约 80 GB 根盘（实际可用空间会因系统占用更少）；用户类型为 root 或 ordinary。
- 输出中的路径、设备名、主机信息如含个人/实例信息，分享前遮盖；只保留“CPU/内存/磁盘容量/OS”等必要结论。
- 磁盘不足、规格不同或 OS 不同只记录，不在本指南里扩容、换镜像或改内核。

### 6.2 进入真实发布目录并确认版本

只进入已经存在的部署目录；不要把完整路径写进报告。例如仅当部署记录确认目录是 `/opt/audio-platform` 时才使用它：

```bash
# 示例；请替换为你实际确认的已部署目录，不要猜路径
cd /opt/audio-platform

if [ -f scripts/setup_cpu.sh ] && [ -f deployment/api/app.py ]; then
  echo "release_root=ok"
else
  echo "release_root=missing"
fi
```

**预期：** `release_root=ok`。如果显示 `missing`，停止后续目录命令，记录“无法确认发布目录”，不要创建目录或重新部署。

确认版本标识：

```bash
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "git_repo=yes"
  git rev-parse --short=12 HEAD
else
  echo "git_repo=no"
fi

if [ -f RELEASE_MANIFEST.csv ]; then
  echo "manifest_present=yes"
  sha256sum RELEASE_MANIFEST.csv
else
  echo "manifest_present=no"
fi

if [ -f README.md ]; then
  grep -m1 -E '最终发布版本|W6' README.md || true
else
  echo "README.md missing"
fi
```

- 预期：`git_repo=yes/no`；有 Git 时显示 12 位 commit；`manifest_present=yes` 和一行 64 位哈希（没有则显示 `no`）；W6 README 可能显示“最终发布版本（W6）”。如果找不到 W6 标记或清单缺失，**记录“版本未核实/W4 或旧副本”，不要写成 W6**。
- 没有 `git` 命令时 `git_repo=no` 是正常结果；不要安装新软件。可把 ECS 的清单哈希与 Windows/实验室/可信发布记录的同一清单哈希人工比较，但不同版本不能混用。
- **W4 云端已部署运行（用户提供文字/截图记录），但 W4 云端单次演示、W4 旧准备资料、本机 W6 smoke、实验室 W6 结果都不能代替 W6 在 ECS 的实际运行证据；当前 ECS 上不是 W6。**

### 6.3 只读查看目录是否存在（不读内容）

仍在部署目录根执行：

```bash
for p in scripts/setup_cpu.sh deployment/config/app.cloud.local.json deployment/.runtime deployment/.venv APC/.venv WavMark/.venv WavMark/checkpoints; do
  if [ -e "$p" ]; then
    printf 'present %s\n' "$p"
  else
    printf 'absent %s\n' "$p"
  fi
done
```

- 预期：每项显示 `present` 或 `absent`。
- 这只证明路径存在/缺失，不证明安装成功；**不要**查看 `deployment/config/app.cloud.local.json`、`deployment/.runtime/` 下的文件或任何 checkpoint 文件内容。缺失就如实记录，不创建、不下载、不重启。

### 6.4 服务状态、监听和回环健康

如果部署方案实际使用 systemd，并且你已经知道单元名，再执行：

```bash
systemctl is-active unified-platform.service 2>/dev/null || true
```

- 预期：`active`、`inactive`、`failed` 或空输出（单元不存在）。不执行 `start/restart/enable`。若显示 `failed`，不要自行重启，交给部署负责人。
- 如果部署没有采用 systemd，写“未采用”，不要为了采证创建单元。普通用户遇到权限错误时也只记录错误。

查看常见端口是否监听（这是只读查询；只记录范围，不公开绑定细节）：

```bash
ss -ltn '( sport = :8000 or sport = :80 or sport = :443 )'
```

- 预期：若使用默认回环模式，可见 `127.0.0.1:8000`（或配置端口）监听；没有输出表示没有这些监听。`80/443` 是否存在取决于实际访问模式，不能仅凭端口判断上线。
- 如果 `ss` 不存在或权限不足，输出会显示 `command not found` 或错误；记录“工具不可用/未核实”，不要安装工具。不要用 `ps auxww` 等方式替代。

仅对已经知道的回环端口做健康状态查询（下面示例是 8000；若部署端口是已知的其他值，只替换 URL 中的端口）：

```bash
curl --noproxy '*' -sS -o /dev/null -w 'http_status=%{http_code}\n' \
  --max-time 3 http://127.0.0.1:8000/api/health || echo "health_curl_failed"
```

- 预期：网关正常响应时输出 `http_status=200`。
- **`200` 只说明 `/api/health` 路由有响应，不证明登录、APC 或 WavMark 功能通过。** 若输出连接失败/超时，记录 `health_curl_failed` 和真实错误，不要启动服务、不要把端口暴露公网、不要修改配置解决。
- 连接失败时先确认：你是在 ECS 上执行吗？服务是否由负责人启动？端口是否确实是已知配置端口？无法仅凭只读检查回答时，写“待部署负责人确认”，不要读完整私有配置来猜。

### 6.5 功能、Nginx、TLS、域名和备案证据

本指南**不**指示运行 `smoke_test.sh`，因为它会产生真实请求、处理音频并写入产物。若你此前已自行运行过功能验收，请只提供脱敏摘要：部署版本/短 commit、机器、日期、运行命令类别、退出码、APC 签名/正确验证/错误验证、Official/CV 编解码、下载、案例、登出后的受保护请求状态。不要提交密码、cookie、原始日志或未遮盖截图。

域名、备案、TLS、Nginx、systemd 每项只按实际状态记录为“已验证 / 未采用 / 未核实”。已有且经你本机脱敏的 `nginx` 配置检查记录、证书验证结果或页面截图可以附上，但不要执行 `sudo nginx -t`、`nginx -T`、读取证书私钥、读取完整配置或原始 journal。模板文件存在不能证明已部署；443 端口、HTTP 200 也不能证明域名/备案/TLS 已完成。

## 7. 常见失败与排查

| 现象 | 可能原因 | 本指南允许的处理 |
|---|---|---|
| Windows 里 `bash: command not found` | 在 PowerShell 直接运行了 Ubuntu 脚本 | 不要在 Windows 原生运行脚本；转到已确认的实验室 Ubuntu 或 ECS Ubuntu 终端；WSL2/WSL 不作为已验证环境 |
| `ssh: connect to host ... timed out` | EIP、SSH 端口、网络或安全组 | 只记录错误；在控制台核对已知网络/端口；不要自行修改安全组、重置密钥或开放端口 |
| `Permission denied (publickey)` | SSH 用户/密钥不匹配 | 使用已有且获授权的密钥和用户；不要改公私钥、不要删除 known_hosts 来强行连接 |
| `git: command not found` | ECS 未安装 git 或当前 PATH 无 git | 记 `git_repo=no`，用 README 标记/清单哈希辨认版本；不要安装软件 |
| `manifest_present=no` / `release_root=missing` | 不在发布根目录、旧版本或部署路径未知 | 对照部署记录在正确目录重试一次；仍失败就记“版本/目录未核实”，不要创建或覆盖文件 |
| `systemctl` 空输出/不存在 | 未采用 systemd 或单元名不同 | 记“未采用/未核实”；不要猜 unit、不要启动服务 |
| `ss` 报权限错误或无此命令 | 受限制用户或工具未安装 | 记录错误并停止该检查；不要安装或用 `ps auxww` 暴露进程参数 |
| `curl: command not found` | ECS 未安装 curl 或不在 PATH | 记录“health 因工具缺失未核实”；不要安装软件或改用暴露请求头的命令 |
| PowerShell 提示 `ssh` 不是可识别的命令 | Windows OpenSSH 客户端不可用 | 用你已经成功登录的 SSH 客户端；不要把重新配置密钥/客户端当作采证步骤 |
| PowerShell `Get-FileHash` 提示找不到路径 | 本机目录写错或清单未解压 | 核对本机已有发布目录后重试一次；仍找不到就记录“本机无清单”，不要下载不明文件 |
| `curl` 连接拒绝/超时/`000` | 服务未启动、端口不同或只监听回环之外 | 仅记录；与部署负责人确认已知端口；不要启动/改端口/暴露公网 |
| 当前是 `root` | 登录了管理员账号 | 只跑第 6.1/6.2/6.4 中只读系统/端口/健康检查；不运行应用脚本、不读 `.runtime`、不运行 smoke；应用证据由普通服务用户提供 |
| 端口是 8123 等非 8000 | 部署人有自定义配置 | 只用用户已知的真实回环端口替换示例 URL 和过滤条件，不读完整配置猜测 |

## 8. 证据提交模板（复制后删去尖括号内容）

```text
采集日期/时区：<实际日期时间>
采集机器：<Windows 本机 / 实验室服务器 / 华为云 ECS>
终端：<PowerShell / Ubuntu SSH shell / 浏览器控制台>
用户类型：<普通用户 / root>
部署版本：<W4 / W6 / 版本未核实；短 commit 或 manifest SHA256>
系统摘要：<架构/CPU/内存/磁盘/OS>
发布目录检查：<release_root=ok/missing；manifest_present=...>
路径存在性：<present/absent 列表>
systemd：<active/inactive/failed/未采用/未核实>
端口与健康：<只写回环/公网范围及 HTTP 状态码>
功能验收摘要：<仅有脱敏历史记录时填写，不运行新 smoke>
域名/备案/TLS/Nginx：<已验证 / 未采用 / 未核实>
时区与时间戳说明：<主机日志时间与记录时间是否一致>
```

W4 云端实际运行已按“用户提供、截图图片待归档”记录；W4 缺失截图/CPU PyTorch 版本仍待补证。README、`docs/cloud_deployment.md` 和 `docs/submission_audit.md` 对“云端 W6 应用安装/运行”的结论保持“W6 未部署/未核实”；不得把本指南中的预期输出当作已经采集到的结果。
