# Public 仓库公开发布审计（W6.3）

审计对象：`audio-protection-platform/` 当前发布树；正式仓库 <https://github.com/zhu-yaqi/audio-protection-platform>，由用户手动创建为 **Public**。本审计只判断“当前文件是否适合提交到 Public GitHub 仓库”，不构成法律意见。

## 1. 结论

**当前发布树（含 W6.9 验收记录）通过 Public 检查。** W6.3 首次 commit 已推送到 GitHub；W6.9 已于 2026-12-26 从远程真实 clone 验收通过（见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md)）。当前树不包含模型权重、wheelhouse、原始训练/评估数据集、论文 PDF/LaTeX/原图、真实凭据、私钥、运行时、虚拟环境、日志或大文件。

仍待确认或不随仓库发布的内容：

- Official WavMark 与 WavMark-CV 权重：不在 Git 仓库中，百度网盘分享由用户创建，但原始模型卡快照和再分发授权仍需确认；本 Agent 未联网验证分享。
- wheelhouse / PESQ / bundled native libraries：不在 Git 仓库中，公开再分发暂缓。
- 项目自写代码的统一 `LICENSE`：尚未选择；Public 可见不等于向第三方授予复用许可。若课程/作者需要明确开源许可，由作者后续决定，不擅自添加。
- W4 华为云截图：用户说明已在另一个支持图像输入的 ChatGPT 对话中提供并查看；本工作区尚未收到截图文件，未归档、未独立视觉复核，未伪造截图。

## 2. 仓库内容分类审计

| 内容 | 位置 | 公开依据 / 授权状态 | 结论 |
|---|---|---|---|
| APC 官方 Python 源码 | `APC/upstream/apcaw-python/` | BSD-2-Clause，`LICENSE` 与 `pyproject.toml` 原样保留；`README.md` 保留上游内容并加入“课程发布省略测试 vectors”的说明，算法源码未改 | 可公开 |
| WavMark 官方源码与 README 图片 | `WavMark/upstream/wavmark/`，含 `data/imgs/structure.png` | MIT，`LICENSE` 原样保留（版权行 `[year] [fullname]` 为上游原文件格式）；上游源码未改 | 可公开 |
| 项目自写代码与脚本 | `WavMark/src/`、`deployment/`、`scripts/`、`docs/` | 课程项目作者自有成果；仓库没有统一 `LICENSE` | 可由作者公开；未授予第三方复用许可 |
| LibriSpeech 示例音频 | `assets/audio/0000_librispeech_5639-40744-0030.wav` 及衍生样例 | CC BY 4.0；`LibriSpeech_ATTRIBUTION.txt` 保留署名、来源与重采样/裁剪修改说明 | 可公开，保留署名 |
| 项目实验聚合结果/表格/图 | `results/apc/`、`results/wavmark/`、`deployment/frontend/assets/cases/` | 项目自有实验输出与本地生成图；未包含第三方原始数据、论文原图或论文 PDF | 可公开 |
| 平台本地截图 | `docs/images/`、`docs/images/w6-final/` | 本地隔离环境平台界面截图，不含密码/密钥；W6.1 历史视觉 gate 未逐张完成但 DOM 16/16 PASS；W6.9 真实 Firefox DOM 16/16 PASS，抽样视觉检查 6 张正常 | 可公开 |
| W6.9 远程 clone 验收记录 | `docs/remote_clone_acceptance_report.md`、`results/deployment/w69_remote_clone_acceptance.json` | 本地验收记录，已脱敏，不含凭据、私钥或实验室绝对路径 | 可公开 |
| W4 云端证据摘要 | `results/deployment/cloud_w4_acceptance_summary.json`、`docs/cloud_w4_acceptance_report.md` | 用户提供文字/截图记录；工作区无截图图片文件，含真实 CV 失败与差异分析 | 可公开；不宣称本工作区视觉验收完成 |
| 模型权重文件/权重 ZIP | 未在发布目录或 Git 中 | Official 原始模型卡授权快照待补；CV 权重再分发授权待确认 | **不得提交到 GitHub** |
| wheelhouse / PESQ / native wheels | 未在发布目录或 Git 中 | PESQ 受限 IPR 与 native library 合规义务未完成 | **不得提交到 GitHub** |
| 原始数据集 / 训练数据 | 未在发布目录或 Git 中 | Common Voice 27.0、FMA、AudioSet、完整 LibriSpeech 未分发 | **不得提交** |
| 论文 PDF / LaTeX / 原图 | 未在发布目录或 Git 中 | 未获确认授权的论文材料未随仓库分发 | **不得提交** |
| 运行时/环境/凭据 | 未在发布目录或 Git 中 | `.runtime`、venv、缓存、日志、密钥/密码/Token 均排除 | **不得提交** |

## 3. `.gitignore` 覆盖范围

`.gitignore` 已覆盖：模型权重（`*.pkl`、`*.pt`、`*.ckpt`、`*.safetensors`、`*.onnx`、`*.h5` 等）、权重/ wheelhouse ZIP、`.wheelhouse/`、`.wheelhouse.tmp.*/`、`*.whl`、`.runtime/`、`deployment/.runtime/`、venv/Conda、缓存（`__pycache__`、`.pytest_cache`、`.cache`、`.coverage` 等）、日志、PID/锁文件、私钥/证书、`.env`、账号/凭据文件、训练数据集目录和临时文件。提交前检查实际暂存列表不能只依赖 `.gitignore`。

## 4. 敏感信息与大文件检查

- 所有 PNG 文本/EXIF 元数据已检查：Matplotlib `Software` 字段与上游结构图 EXIF 分辨率/方向信息；未发现路径、用户名或凭据。
- 文本文件扫描未发现实验室绝对路径、个人邮箱/用户名、私钥块、GitHub/AWS Token 或真实凭据；代码中的 `password`/`secret`/`token` 行是变量名而非秘密值。
- 发布目录无 symlink、无 `.git`（初始 W6.3 检查时）、无 `.runtime`/`.venv`/`.conda`/`.pythons`/`.wheelhouse`、无 `.pkl`/`.pt`/`.whl`/`.key`/`.pem`/`.log`。
- 最大单文件为 882,044 bytes 的 LibriSpeech 示例 WAV；不存在意外的大文件或模型 blob。
- WavMark-CV 训练数据、历史 checkpoint、训练日志、原始全量结果均未进入发布目录。

## 5. 与模型权重/网盘的关系

Public 仓库只包含代码、文档、示例音频和实验结果，不包含权重。README 中的百度网盘链接/提取码由用户提供，目标 `audio-protection-weights-v1.0.zip` 的实际大小 41,359,714 bytes、SHA256 `0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883` 已在本机核对；本 Agent 未联网验证网盘下载内容或授权。公开代码仓库不等于权重再分发授权已确认。
