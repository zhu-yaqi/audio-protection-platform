# 最终发布前补充审计（W6.1 / W6.2 / W6.3 / W6.9）

W6.1 只修订发布副本与隔离验收材料，没有重训、修改论文算法、重建原始环境、连接 ECS、上传网盘或执行 GitHub push；新增解释器安装均在私有 `.validation` 新目录。W6.2 只同步用户提供的 W4 云端证据、百度网盘分享信息与发布文档，没有连接/修改 ECS、上传制品、初始化 Git 或 push，也没有新增功能。W6.3 只完成 Public 仓库 URL 替换、公开发布审计、`.gitignore` 完善、清单重建与发布目录本地首次 commit；未修改算法/权重/历史结果，未 push、未连接 ECS。W6.9 只新增远程 clone 验收报告/JSON、同步状态、重建清单并形成本地记录 commit；未修改运行代码、算法/权重/阈值/历史结果，未 push、未连接 ECS、未上传网盘。权重 ZIP / wheelhouse ZIP 保持原 SHA256；wheelhouse 许可问题未解决前不公开分发。

## 1. 云端信息更正与 W4 云端证据

用户确认北京四 ECS `audio-protection-ecs` 已购买且 SSH 登录成功（4 vCPU / 8 GiB / 80 GiB SSD、Ubuntu 22.04.5、EIP/SSH key 已配、387 元代金券抵扣、运行中），并提供 2026-12-25 **W4 版本**在 ECS 上的实际运行结果：普通用户 `audioapp`、`/opt/audio-platform/release`、Python 3.11.9/3.10.22、三套 `.venv`、仅回环 `127.0.0.1:8000`、SSH 隧道访问 Windows `127.0.0.1:18000`、health `ok`、内存 7.4 GiB/可用 6.7 GiB/根分区剩余 66 GiB；APC 成功/失败、Official BER 0%/PESQ 4.643、CV BER 46.88%/low confidence/PESQ 4.637、案例 15,180/15,240 等结果已写入 [cloud_w4_acceptance_report.md](cloud_w4_acceptance_report.md) 与 [cloud_w4_acceptance_summary.json](../results/deployment/cloud_w4_acceptance_summary.json)。这些是用户提供的文字/截图记录；用户说明真实截图已在另一支持图像输入的 ChatGPT 对话中提供并查看，但**截图图片文件尚未同步到本工作区，本工作区未独立视觉复核或归档**；实际 CPU PyTorch 版本也待截图。

W4/W6 区分：ECS 上运行的是 W4，不是 W6 发布版；W6.1 本地隔离验收与 W6.9 远程 clone 验收分别记录（W6.9 已通过，见第 11 节），W6 仍未部署到 ECS。W4/W6 演示音频 SHA256 不同（W4 为 CC0 合成音，W6 为 LibriSpeech 衍生音），WavMark worker/权重配置/阈值/长音频协议/PESQ 代码一致；云端 CV 失败的已确认/未确定原因见差异报告。当前 SSH 隧道访问不是公开网站；备案未办理（课程老师说明不要求）、TLS/公开 HTTP 未采用、Nginx 未核实；systemd 仅见 `ces-uniagent.service`，未配置应用自启。只读补证见 [cloud_evidence_collection_guide.md](cloud_evidence_collection_guide.md)，不要求重新部署 W6。

## 2. 安装与权限核对

README 把运行要求、权重/依赖制品、联网/离线流程、初次登录、启停及 smoke 放在技术内容之前。联网流程调用现有脚本；离线流程明确要求预置两个精确 CPython 与 wheelhouse，不声称 wheelhouse 包含 Python。

- 全新 wrapper 直连安装完成：3.11.9 / 3.10.22，exit 0，9.592 秒，含探测 10.142 秒；最新脚本发现分支 0.358 秒通过。
- 继承代理路径尝试 1,777 秒停滞后终止，exit 143，保留失败；不能承诺任意网络均可靠。
- 自动发现排除 uv `.temp` 未完成目录；补装时保留已明确指定的另一个解释器路径。精确版本校验未放宽。
- admin/teacher API 和前端权限相同；产物为登录态共享命名空间，没有按创建者 ACL。见 [permissions_audit.md](permissions_audit.md)。

## 3. W6.1 浏览器与权限执行结果

Firefox 162 / geckodriver 0.37.1、1440×1000：本轮 native WebDriver DOM **16/16 PASS，68.0 秒**，包括登录/首页、APC 签名/正确与错误验证、Official/CV 编解码、真实浏览器 WAV 下载、案例、teacher 登录与最终登出。两份下载各 256,684 bytes，WAV 头与 SHA256 已核对。

当前图片输入不可用，截图未能视觉查看，整体 visual gate 保持 **INCOMPLETE**。16 张最终状态截图在 `docs/images/w6-final/`，摘要为 `results/deployment/browser_acceptance_summary.json`；旧截图及 baseline 单独保留。测试代码的 URL/参数/页签与标签断言适配失败均保留，最终成功没有修改业务代码。

独立 HTTP 检查确认 admin/teacher 均能下载 admin 产物（相同 SHA256），匿名和正常登出后返回 401；这证明登录态共享命名空间，不是多租户隔离。服务和测试浏览器已停止，8123/4444 无监听。

## 4. 再分发

68 个 wheel / 63 个包已做许可元数据与包内材料清点，见 [wheel_license_inventory.csv](../results/deployment/wheel_license_inventory.csv)。PESQ 受限 C 实现为暂缓公开分发项；另有 bundled native libraries 的完整许可/对应源码/替换义务需完成。Official 原始模型卡授权快照、CV 权重作者/课程授权、自写代码 LICENSE 尚待确认。用户已手动创建权重百度网盘分享并在 README 填入链接/提取码，本 Agent 未联网验证下载内容，且分享存在不等于再分发授权已确认。LibriSpeech CC BY 4.0 的来源和衍生处理已补明确。完整说明见 [third_party_licenses.md](third_party_licenses.md)。

## 5. 文件清单重新生成（以后改链接后也必须执行）

在本地发布仓库根目录、停止所有本目录测试后运行以下命令。此操作只覆盖发布清单；不上传或连接服务。生成器会拒绝 symlink、环境/运行时/权重/二进制包，清单不包含自身和 `.git`。

```bash
python3 - <<'PY'
from pathlib import Path
import csv, hashlib

def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

root = Path.cwd()
if not (root / 'scripts/setup_cpu.sh').is_file():
    raise SystemExit('Run from the release repository root')
blocked_parts = {'.venv', '.conda', '.runtime', '.pythons', '.wheelhouse',
                 '__pycache__', '.validation', '.pytest_cache'}
blocked_suffixes = {'.pt', '.pkl', '.whl', '.key', '.pem', '.sk', '.log', '.pyc'}
files = []
for path in root.rglob('*'):
    rel = path.relative_to(root)
    if '.git' in rel.parts:
        continue
    if path.is_symlink():
        raise SystemExit('Refuse symlink: ' + rel.as_posix())
    if any(part in blocked_parts or part.startswith('.wheelhouse.tmp.') for part in rel.parts):
        raise SystemExit('Excluded runtime/environment present: ' + rel.as_posix())
    if not path.is_file() or rel.as_posix() == 'RELEASE_MANIFEST.csv':
        continue
    if path.suffix.lower() in blocked_suffixes or path.name.startswith(('audio-protection-weights-', 'audio-protection-wheelhouse-')):
        raise SystemExit('Excluded artifact present: ' + rel.as_posix())
    files.append(path)
rows = [(p.relative_to(root).as_posix(), p.stat().st_size,
         sha256(p))
        for p in sorted(files)]
with (root / 'RELEASE_MANIFEST.csv').open('w', newline='', encoding='utf-8') as stream:
    writer = csv.writer(stream)
    writer.writerow(['path', 'size_bytes', 'sha256'])
    writer.writerows(rows)
print('manifest entries:', len(rows))
for relative, size, digest in rows:
    path = root / relative
    assert path.stat().st_size == size
    assert sha256(path) == digest
print('all entries rechecked')
PY
```

该命令还需做敏感内容人工审阅，不能只凭扩展名或哈希证明没有秘密。W6.2 已在填入用户提供的网盘链接/提取码并同步文档后重新生成清单；W6.9 在追加验收报告/JSON并同步文档后再次重新生成并完成远程 clone 验收（见第 11 节）；未来任何 README/文档/截图/授权说明、运行代码或脚本修改仍需再次重新生成清单，并对受影响路径重新验收。

## 6. 时间与证据边界

会话给出的日期为 2026-12-20，主机 `date -Is` 与 W6.1/W6.2 测试日志显示 2026-12-25，W6.9 验收日志显示 2026-12-26；用户提供的 W4 云端证据日期为 2026-12-25。没有更改系统时钟或篡改历史原始时间戳；测试顺序、exit code、耗时有本机记录，日期需用户核对后对外引用。该差异不当作独立日历日期证明。

历史 HTTP smoke / pytest 结果、当前 GUI 自动化断言与视觉验收状态分别记录，不能互相替代。最终 GUI 状态以 [browser_acceptance_summary.json](../results/deployment/browser_acceptance_summary.json) 为准。

## 7. 最终静态检查

W6.3 最终检查：59 个 Python 文件 AST、11 个 shell `bash -n`、1 个 JavaScript `node --check`、51 个文档 bash 代码块和 94 个相对 Markdown 链接均通过；全部 JSON 可解析，22 条案例来源文件的大小/SHA256 与 16 张 W6 截图哈希全部一致；发布目录无 symlink、无 `.runtime`/venv/权重/wheelhouse/缓存，敏感模式扫描 5 处仅为代码变量名 `password`/`secret`/`token` 的误报，未发现真实凭据或实验室绝对路径。权重 ZIP 仍为 41,359,714 bytes/SHA256 `0fabe3dc…920883`，解包校验与临时目录 `install_weights.py` 安装/复检通过；wheelhouse ZIP 仍为 382,163,812 bytes/SHA256 `8312cb15…ff15e`，保持暂缓公开。修改文件完整列表见 [final_release_changes.md](final_release_changes.md)。

## 8. W6.1 收尾补充

- GUI 自动化之后的真实 HTTP smoke 在隔离副本重新运行：38.185 秒通过；同步最新脚本后再次运行最终为 34.468 秒，`status=pass`、`algorithm_roundtrip_status=exact`；APC 正确/错误验证、Official/CV 的 BER、Exact、SNR、PESQ 与 teacher/登出 401 见 `results/deployment/w61_http_smoke.json` 和 `clean_install_test_report.md` 2.4.1。
- 云证据采集指南已改为初学者版：区分 Windows 本地 PowerShell、实验室 Ubuntu 终端、ECS Ubuntu SSH 终端和网页控制台；给出 root/普通用户识别、直接可复制的只读路径、版本、端口、健康检查命令、预期输出及失败排查，并明确不运行部署/重启/smoke。
- 本轮启动的隔离服务与浏览器测试进程已停止；发布目录不包含 `.runtime`、`.pythons`、venv、wheelhouse、权重、测试临时文件、账号或密钥。
- W6.1 时 README 快速开始按“取得仓库 → 安装精确 Python → 安装权重 → 创建环境 → 检查 → 启动 → smoke → 浏览器登录/验证 → 停止”排列；当时 GitHub URL 与网盘链接为待填占位符（W6.2 已填网盘链接，GitHub URL 仍待用户确认真实仓库后替换），不能称为已完成远程克隆。
- 在隔离副本按最终脚本复核了快速开始的分段步骤：`install_python.sh` 发现精确解释器、`install_weights.sh --check-installed`、`setup_cpu.sh --offline --wheelhouse ... --port 8123 --cores 4` 保留三套现有环境并验证通过、`check_env.sh` PASS、`start.sh` 健康启动、两次真实 HTTP smoke 通过、`stop.sh` 停止且无 8123/4444 监听。W6.1 当时远程 GitHub clone 仍未执行（后续 W6.9 已完成，见第 11 节）。

## 9. W6.2 最终信息同步与云端证据归档

- 仅修改发布副本文档/证据并新增 `docs/cloud_w4_acceptance_report.md`、`docs/cloud_w4_acceptance_summary.json`、`docs/w6_9_remote_clone_acceptance.md`、`docs/images/cloud-w4/README.md`；未修改 APC/WavMark 算法、worker、模型权重、阈值、PESQ 实现、既有云端服务，未重训，未连接 ECS，未执行 Git 初始化/push 或上传。
- 用户提供的华为云 W4 证据已按“用户文字/截图记录”归档（实例、部署目录、用户、venv、health、APC 成功/失败、Official BER 0% / PESQ 4.643、CV BER 46.88% / low confidence / PESQ 4.637、案例 15,180/15,240）；**工作区收到截图文件 0 张，未做独立视觉复核**；用户说明真实截图已在另一支持图像输入的 ChatGPT 对话中查看。W4 已部署运行，W6 未上云；域名/TLS/Nginx/公开 HTTP 未采用或未核实，备案按课程老师说明不要求，systemd 仅见 `ces-uniagent.service`，无应用自启证据。
- W4/W6 差异分析：已确认演示音频 SHA256/来源不同（W4 合成 CC0 `3cdddb…f44df` vs W6 LibriSpeech 衍生 `ee68fa…686c`）；WavMark worker/权重 SHA/阈值/协议/PESQ 代码一致；W4 本地合成音冒烟同样出现 CV `low_confidence` 50% BER；云端精确音频哈希/实际输入消息/CPU PyTorch 版本/checkpoint 在线哈希未确认，Official/CV BER 与 W4 本地的小差异未完全定因。
- 百度网盘权重分享已按用户提供信息写入 README（分享名称“语音识别与合成课程项目”，链接 <https://pan.baidu.com/s/1-XOje6VJlMRLl1NFjgzT2g>，提取码 `1234`），但本 Agent 未联网验证下载内容/授权，已明确标注；wheelhouse 未提供下载链接且保持暂缓公开；许可证待确认项未删除、模型未替换。
- GitHub 仓库 <https://github.com/zhu-yaqi/audio-protection-platform> 已在 W6.3 由用户确认创建为 Public，README 与其他文档的 URL 占位符已替换；W6.2/W6.3 时本地首次提交已完成但尚未 push、W6.9 未执行（后续首次 push 与 W6.9 均已完成，见第 11 节）。
- 最终 `RELEASE_MANIFEST.csv` 已重新生成并逐项校验（212 条文件记录；加清单自身共 213 个文件；无删除、无禁区文件），W6.1 既有本地 34.468 s HTTP smoke、两模型 BER=0% 等结果保持不变，未把 W4 云端与 W6.1 本地结果混写。

## 10. W6.3 最终 GitHub 提交准备

- GitHub Public 仓库已由用户手动创建：<https://github.com/zhu-yaqi/audio-protection-platform>；README 与其他文档中的 `<YOUR_GITHUB_REPOSITORY_URL>` 和“计划仓库/占位符”表述已替换为真实仓库地址与 clone 命令；W6.3 交付时保留“尚未 push、W6.9 未执行”状态（后续首次 push 与 W6.9 已完成，见第 11 节）。
- 新增 [public_release_audit.md](public_release_audit.md)：当前发布树可提交 Public；APC BSD-2-Clause、WavMark MIT、LibriSpeech CC BY 4.0（含署名与衍生说明）、项目自有结果与截图已分类；模型权重、wheelhouse/PESQ、原始数据集、论文原图不在 Git 中且不提交；项目自写代码统一 LICENSE 仍未选择（不影响本次公开可见，但未授予第三方复用许可）。
- `.gitignore` 已扩展到权重后缀/权重 ZIP、wheelhouse、runtime、venv/Conda、缓存、日志、PID/锁文件、私钥/证书、`.env`、账号/凭据、训练数据集目录和临时文件；提交前实际暂存列表已检查，不依赖忽略规则单独兜底。
- 公开信息检查：全部 PNG 元数据仅 Matplotlib Software 与上游 structure.png EXIF 分辨率/方向；文本未发现实验室绝对路径、个人邮箱/用户名、私钥、Token、真实密码；无 symlink、无权重/wheelhouse/运行时/日志/临时文件；最大文件 882,044 bytes 示例 WAV，无明显大文件/模型 blob。
- 保留 W4 云端真实运行文字记录与外部 ChatGPT 查看截图说明、CV 单次失败、W4/W6 音频差异分析；本工作区未收到截图文件，未伪造归档或宣称本工作区视觉验收。W6.1 本地 34.468 s smoke、BER 0% 等结果不变。
- 剩余操作清单已收敛到实际课程提交：W6.3 交付时为首次 push、push 后 W6.9、确认网盘下载与授权、课程平台提交；不再安排 PPT/答辩/重训/ECS 重部署/新功能。W6.9 后剩余操作更新为推送本次验收记录 commit、确认网盘与授权、课程平台提交（见 `user_remaining_actions.md`）。最终文件数量、总大小、清单 SHA256、本地 commit ID 与暂存检查结果记录在最终交付报告，不把 commit ID 写回仓库以避免自引用。

## 11. W6.9 最终远程 GitHub Clone 验收

- 2026-12-26 从 Public 仓库 <https://github.com/zhu-yaqi/audio-protection-platform> 真实 clone 到全新独立目录：clone 退出码 0，分支 `main`，commit `de79bd542ac3b44c3e9d319b64d36dc4b35a8523`，未观察到 tag，工作树干净，214 个跟踪文件，0 symlink；清单 213 条、总 14,514,753 bytes、清单 SHA256 `db863711319a36245e1175b85a1772b72bb245f4d8a36a76bddff1c76b20e23a`，缺失/大小/哈希/多余文件均为 0。详细报告见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md) 与 [w69_remote_clone_acceptance.json](../results/deployment/w69_remote_clone_acceptance.json)。
- 全新安装：`install_python.sh` 在移除本次命令代理变量后直连 13 秒、exit 0 安装精确 Python 3.11.9/3.10.22（继承代理尝试约 10 分钟停滞被终止，不计成功）；权重使用工作区本地同哈希副本（41,359,714 bytes、SHA256 `0fabe3dc…920883`），安装与复检 exit 0；`setup_cpu.sh --port 18765` 使用文档列出的 Tsinghua PyPI 与阿里云 PyTorch CPU 镜像联网完成，175 秒、exit 0，生成 68 个 wheel/372M 并创建三套全新 venv；默认 PyPI 直连因约 0.1 MB/s 过慢被中断，未使用离线 wheelhouse。三套 `pip check` 均通过，WavMark `torch==2.5.1+cpu`、`cuda_available=False`；`check_env.sh` 5 秒、exit 0、PASS。
- 运行验收：`start.sh` 7 秒 exit 0、health ok；`smoke_test.sh` 42.003 秒、exit 0、`status=pass`、`algorithm_roundtrip_status=exact`（APC 签名 0.494 s/验证 0.409 s/未签名 1.162 s `SIGNATURE_INVALID`；Official BER 0.0%、Exact true、SNR 33.9458 dB、PESQ 4.0079、7 段/0 skip；CV BER 0.0%、Exact true、SNR 26.6496 dB、PESQ 2.3195、6 段/1 skip；22 条案例来源与受保护资源、teacher 与登出 401 通过）；`stop.sh` exit 0、18765 无监听。
- GUI：复用 W6.1 最终 WebDriver harness（仅临时副本端口 8123→18765，不改发布代码），Firefox 162.0/geckodriver 0.37.1 自动 DOM 16/16 PASS、83.32 秒、50 张截图、两个真实浏览器下载各 256,684 bytes 且 WAV 头有效；Agent 抽样视觉查看 6 张关键截图正常，未对全部 50 张逐张做视觉 gate，W6.1 历史 `visual_gate=INCOMPLETE` 原样保留。harness 自行启停服务并确认端口无监听、geckodriver 退出码 0、无残留进程。
- 边界：W6.9 未联网验证百度网盘下载或授权（使用本地同哈希副本）；未重跑离线安装路径；未连接/修改 ECS，W6 未上云；未修改算法、权重、阈值或历史结果；未执行 GitHub push。
- 本次文件变更：13 个已跟踪文件修改（README、clean_install_test_report、cloud_deployment、cloud_w4_acceptance_report、final_release_audit、final_release_changes、github_publish_guide、manual_todo、public_release_audit、submission_audit、user_remaining_actions、w6_9_remote_clone_acceptance、cloud_w4_acceptance_summary.json），新增 `docs/remote_clone_acceptance_report.md` 与 `results/deployment/w69_remote_clone_acceptance.json`，并重新生成 `RELEASE_MANIFEST.csv`；无删除，无受限制品进入仓库。
- W6.9 最终静态检查：59 个 Python 文件 AST、11 个 shell `bash -n`、1 个 JavaScript `node --check`、30 个 JSON 解析、26 个 Markdown 文件的 108 个相对链接和 47 个 `bash`/3 个 `sh` 代码块计数均通过（无断链）；22 条案例来源文件的大小/SHA256 与 16 张 W6 截图哈希全部一致；发布目录无 symlink、无运行时/环境/权重/wheelhouse，最大文件 882,044 bytes。敏感模式扫描仅见上游公开作者邮箱（3 处，位于第三方原始元数据）与 `docs/api_reference.md` 的 `ADMIN_PASSWORD` 示例占位；未发现实验室绝对路径、主机名、私钥、Token，本次验收生成的账号/会话/密钥值扫描 0 命中。
