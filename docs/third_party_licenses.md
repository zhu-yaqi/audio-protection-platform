# 第三方代码、模型、数据与依赖许可说明

本文件是发布目录的许可与来源清点，不构成法律意见。Public 仓库当前树的逐项公开审计见 [public_release_audit.md](public_release_audit.md)：当前树允许公开提交，但模型权重、wheelhouse、原始数据集及任何受限制品不随 GitHub 仓库发布。公开发布或商业使用前仍应由课程负责人复核。

## 1. 随仓库分发的源码

| 组件 | 位置 | 许可 / 署名 | 处理 |
|---|---|---|---|
| APC 官方 Python 实现 `apcaw` | `APC/upstream/apcaw-python/` | **BSD-2-Clause**；`LICENSE` 与 `pyproject.toml` 原样保留；`README.md` 保留上游内容并加入“课程发布省略测试 vectors”的说明 | 未修改上游算法源码；保留版权与免责声明 |
| WavMark 官方实现 | `WavMark/upstream/wavmark/` | **MIT**（`LICENSE` 文本保留；原文件版权行仍为上游占位格式 `[year] [fullname]`）；仓库内 README 图片 `data/imgs/structure.png` 属上游 MIT 内容 | 未修改上游算法源码；保留原许可与来源 URL、commit 记录 |
| 本项目自写复现代码、网关、前端、脚本与文档 | `APC/` 自有文件、`WavMark/src/`、`deployment/`、`scripts/`、`docs/` | **仓库内未新增统一许可证声明** | 默认由项目作者保留权利；如计划开源，请由作者明确选择并添加 LICENSE，不要覆盖或改写第三方许可 |

上游来源（实验记录中核对）：

- APC: <https://github.com/GY19A/asymmetric-phase-coding-audio-watermarking>，本地上游 commit `7b06a77d452d714adb876d51e32f266c76893bc4`（APC 项目记录）。
- WavMark: <https://github.com/wavmark/wavmark>，本地上游 commit `6ab3bf7ce0679e5b5cfeff3a62e8df9cd2024b37`。

## 2. 模型权重（不进入 GitHub，单独压缩包）

| 权重 | 来源 | 许可与再分发说明 |
|---|---|---|
| Official WavMark step 59000 | `M4869/WavMark` 发布权重，文件 `step59000_snr39.99_pesq4.35_BERP_none0.30_mean1.81_std1.81.model.pkl`，SHA256 `7a3d…3144` | 上游代码仓库为 MIT；项目实验记录将模型卡标为 MIT。公开分发前仍应保存并复核对应模型卡版本、发布来源及其适用于该权重文件的许可记录；不可仅凭代码仓库许可证推断所有模型文件许可 |
| WavMark-CV Final step 69350 | 本项目在 Common Voice 27.0 上从零训练（seed 42，69,350 optimizer steps）；部署别名 `wavmark_cv_step_069350.pt`，SHA256 `6619…0249` | 仓库内没有独立的第三方权重许可文件。上传网盘/公开再分发前，需由模型作者与课程负责人确认权重权利、训练数据条款/适用性、课程共享范围及是否允许公开下载；未确认前不得将其描述为获许可公开分发 |

两个权重均不含 APC 私钥、账号或会话密钥。APC 的演示 Ed25519 keypair 在目标机初始化时生成，不随仓库或权重包分发。

用户已手动创建百度网盘权重分享（分享名称“语音识别与合成课程项目”，链接/提取码见 README）。本 Agent 未上传、未联网验证分享文件内容/可用性；**分享已创建不等于再分发授权已确认**。在下列授权事项有可保存的结论前，不要进一步公开传播或把该分享描述为已获许可。GitHub Public 仓库中**不含**模型权重、wheelhouse、原始数据集或论文原图；权重只通过网盘链接获取。

### 2.1 授权待确认项

- **课程/作者代码授权：**本项目自写代码目前没有统一 LICENSE。公开 GitHub 仓库并不自动授予他人使用权。若课程要求开源，需作者明确选择许可证后再添加；不改写 APC/WavMark 上游许可证。
- **CV 权重：**需模型作者和课程负责人书面确认权重可上传网盘、可供助教下载/使用，以及是否可公开再分发。确认 Common Voice 27.0 的具体数据许可版本、训练/衍生模型条款和课程用途边界。
- **Official 权重：**复核模型卡/权重下载发布记录，确认 MIT 记录确实适用于该 checkpoint，并保留来源与许可快照。
- **PESQ：**wheelhouse 中包含 PESQ 0.0.4 wheel，且平台会用 PESQ 做质量指标。Python 包元数据的 MIT 标注不自动覆盖 ITU-T P.862 算法/实现的使用或再分发条款。公开 wheelhouse、对外提供服务或商业使用前，应由课程负责人/法务核实适用许可与用途限制；如不能确认，可不公开 wheelhouse，并由助教按获授权方案构建依赖。
- **LibriSpeech：**保留 CC BY 4.0 署名及重采样/裁剪说明；公开包与网盘材料需继续保留 attribution 文件与来源链接。
- **第三方 wheel：**发布 wheelhouse 前逐个核查其 `METADATA`/`LICENSE` 和依赖的再分发义务；当前 manifest/SHA 仅证明文件内容完整性，不等同于法律许可审计。需课程负责人确认是否允许将整个 wheelhouse 作为可下载制品发布。


## 3. 音频、截图与图表

### 3.1 LibriSpeech 演示音频

`assets/audio/` 保留 `APC/upstream/apcaw-python/tests/media/0000_librispeech_5639-40744-0030.wav` 的逐字节副本；`deployment/frontend/assets/samples/wavmark_demo_8s.wav` 与 `wavmark_demo_1s.wav` 是从该文件重采样为 16 kHz 单声道并裁剪的衍生版本。

- 来源：LibriSpeech ASR corpus `test-clean`，OpenSLR SLR12。
- 许可：**Creative Commons Attribution 4.0 International (CC BY 4.0)**，<https://creativecommons.org/licenses/by/4.0/>。
- 署名与说明：`assets/audio/LibriSpeech_ATTRIBUTION.txt`（署名 V. Panayotov, G. Chen, D. Povey, S. Khudanpur, ICASSP 2015）。
- 修改说明：仅重采样至 16 kHz 单声道并按示例时长裁剪；未用于重新训练，也不作为论文基准结果。

### 3.2 结果图、案例与截图

- `results/apc/`、`results/wavmark/`：由本项目已有实验结果 CSV/JSON 生成的聚合表和图表；不是论文原始图。
- `deployment/frontend/assets/cases/`：平台案例页使用的 8 张本地结果图，来源文件与 SHA256 在 `deployment/config/cases_data.json` 中登记。
- `docs/images/`：平台本地 Firefox headless 历史 14 张和 `w6-final/` 本轮 16 张未视觉复核截图；应对应 `results/deployment/browser_acceptance_summary.json` 中明确列出的实际验收日期/范围，旧截图不得冒充最终版本截图。截图不包含登录密码或密钥。
- 未随仓库分发论文 PDF、arXiv LaTeX 源、论文原图或未获确认许可的原始数据集/处理音频。

## 4. Python 运行依赖

依赖通过锁文件声明并由 wheelhouse 安装，**不把第三方源码/二进制 vendor 进 Git 仓库**。主要组件与许可概况（以各 wheel 的 `METADATA`/`LICENSE` 为准）：

- FastAPI（MIT）、Starlette（BSD-3-Clause）、Uvicorn（BSD-3-Clause）、Pydantic（MIT）、python-multipart（Apache-2.0）。
- NumPy（BSD-3-Clause 及组件声明）、SciPy（BSD-3-Clause）、cryptography（Apache-2.0 OR BSD-3-Clause）、reedsolo（MIT/Public Domain）、soundfile（BSD-3-Clause，底层 libsndfile 为 LGPL）。
- PyTorch / torchaudio 2.5.1+cpu（BSD-style；CPU wheel 不含 NVIDIA/CUDA 组件）。
- librosa（ISC）、resampy（ISC）、numba/llvmlite（BSD-2-Clause）、huggingface_hub（Apache-2.0）、PyYAML（MIT）、tqdm（MPL-2.0 AND MIT）、SoXr（LGPL）。
- **PESQ 0.0.4：暂缓公开再分发。** 对实际 wheel 的检查发现 7 个 C/header 文件含受限 PESQ IPR 声明；Python wrapper 的 MIT 不等于 C 实现的授权。`pesq/pesq.h` 的许可仅列举特定理解/评估/复杂度分析、符合性验证及须满足条件的 ITU 工作等用途，其他用途/应用要求另行 PESQ 许可，并限制复制、修改、分发和商业使用。不能简化为“非商业研究随意可用”。发布 wheelhouse 前需确认真实适用授权；现有安装脚本会构建/安装 PESQ，获准运行代码不代表允许公开分发其二进制。

### 4.1 实际 wheelhouse 清点（68 个 wheel / 63 个包）

对现有 wheelhouse 逐项检查 ZIP 内 `METADATA`、声明的 License-File 与实际许可/NOTICE：68/68 包含许可材料，声明的 License-File 均存在。可公开的逐文件名称、SHA256、许可及审查状态见 [wheel_license_inventory.csv](../results/deployment/wheel_license_inventory.csv)。该表是合规待办分类，不是法律放行结论。

- 55 个 wheel 归为保留版权/许可/NOTICE 等义务；2 个（certifi、tqdm）需核对 MPL 文件级来源/源码可得性；tqdm 的 MPL 与 MIT 部分需分别遵守，不是任选其一。
- 7 个二进制 wheel 需解决 bundled library 对应源码/完整许可/替换或重链接条件：两版本 NumPy、两版本 SciPy、scikit-learn、SoundFile 和 SoXR。NumPy/SciPy 含 GCC exception 的 libgfortran 与 LGPL libquadmath；部分 wheel 未检出完整 LGPL/GPL 法律文本或对应源码/有效书面提供承诺。仅给通用项目主页链接不足以证明已履行义务。
- 3 个需继续核对 bundled native components：PyTorch 的 libgomp 源码/exception 映射、torchaudio 的 SoX/FFmpeg bridge 与实际链接依赖、cryptography 的 native dependency notice 映射。文件名本身不能证明包含 GPL 或 CUDA 组件。
- 1 个（PESQ）为 **HOLD_RESTRICTED**。在授权及上述义务未解决前，现有 wheelhouse ZIP **不标记为可公开再分发**，不要上传公开网盘。
- Official 权重的 MIT 模型卡声明目前只有本地二级审计记录（`M4869/WavMark` revision `0ad3c7b74f641bddb61f6b85cdf2de0d93a5bfef`）；未在现有材料中找到原始卡片许可快照。需补原始授权证据后再公开权重。CV 权重授权同样未确认。


系统依赖若由管理员另行安装：`libsndfile1`（LGPL）、可选 `ffmpeg`（具体分发版本的 GPL/LGPL 条件取决于编译配置）。本发布仓库不附带 FFmpeg 二进制。

## 5. 数据集与结果边界

- LibriSpeech：CC BY 4.0；本仓库仅保留上述 1 条 10 秒音频及 2 条衍生演示片段，不附带 LibriSpeech 全量数据。
- Common Voice 27.0：用于 WavMark-CV 训练；本仓库不附带原始音频、说话人元数据或逐样本 manifest。
- FMA、AudioSet 及其他训练/评估数据：不随本仓库分发；其原始许可、平台条款和研究用途限制各不相同。
- 详细数值与实验口径见 [experiment_results.md](experiment_results.md) 和 [case_analysis.md](case_analysis.md)。
