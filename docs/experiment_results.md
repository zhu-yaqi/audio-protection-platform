# 实验结果与指标说明

本文只整理仓库内已有、可追溯的真实实验结果，不新增或编造实验。完整表格与来源位于 `results/`；其中 APC 与 WavMark 的原始汇总由各自研究目录只读复制而来，未在 W6 中重新训练或重跑论文实验。

## 1. APC 复现结果

### 1.1 PCM16 主实验（Phase 4，LibriSpeech test-clean，1,905 clips）

来源：`results/apc/tables/table1_verification_rate.csv`、`table1_quality_vs_paper.csv`。

| 条件 | 本地 verified / n | 本地验签率 | 论文 verified / n | 说明 |
|---|---:|---:|---:|---|
| Identity | 1,902 / 1,905 | 99.84% | 1,902 / 1,905 | 与论文计数一致 |
| MP3 128k | 1,901 / 1,905 | 99.79% | 1,900 / 1,905 | 本地 +1 |
| OGG 128k | 1,869 / 1,905 | 98.11% | 1,873 / 1,905 | 本地 −4，主要失败来源 |
| FLAC | 1,902 / 1,905 | 99.84% | 1,902 / 1,905 | 与论文计数一致 |
| Resample 16k | 1,901 / 1,905 | 99.79% | 1,902 / 1,905 | 本地 −1 |
| Low-pass 8k | 1,901 / 1,905 | 99.79% | 1,902 / 1,905 | 本地 −1 |
| Tail zero 10% | 1,902 / 1,905 | 99.84% | 1,902 / 1,905 | 与论文计数一致 |
| Tail zero 20% | 1,902 / 1,905 | 99.84% | 1,902 / 1,905 | 与论文计数一致 |
| **合计** | **15,180 / 15,240** | **99.61%** | **15,185 / 15,240** | 60 条失败，0 wrong-key/unsigned 接受 |

- Identity 音质（`table1_quality_vs_paper.csv`）：PESQ-WB **3.8145**（论文 3.82）、STOI **0.99596**（论文 0.996）、SNR **21.317 dB**（论文 21.4）、PSNR **41.116 dB**、LSD **8.656 dB**（论文 8.6，LSD 计算口径有差异）。
- Tail zero 10% PESQ **2.5750**（论文 2.58）；Tail zero 20% **2.0319**（论文 2.04）；FLAC 与 identity bit-exact（最大 int16 差 0）。
- 失败集中在少数样本与 OGG 条件；完整失败明细来自项目 Phase 4/Phase 6 汇总，本发布只保留聚合结果与诊断 JSON（`results/apc/phase4_closed_loop_diagnostic.json`）。

### 1.2 负控制与错误验证

来源：`results/apc/tables/negative_controls_summary.csv`。

- Phase 5A 五个消融配置：wrong-key **0 / 76,200** 接受，unsigned **0 / 9,525** 接受，共 85,725 次调用、0 执行错误；工程/安全字段均为 PASS。各攻击条件重复调用并非独立样本，汇总置信区间只描述性使用。
- Phase 4 PCM16 与 Phase 4B 未量化候选：wrong-key 0 / 15,240、unsigned 0 / 1,905。
- Phase 5B 逐 Δ 操作点负控制 **NOT_RUN**；不能把 Δ=1.0 的历史 controls 当作逐点 controls。
- 真实错误验证案例（Phase 1/E07）：正确密钥验证水印音频成功；错误公钥验证水印音频失败；正确密钥验证未签名原音失败。E07 在 3 条官方 10 秒 clips × 7 个条件下全部满足预期（来源：`results/apc/smoke_test.json` 与 APC 原研究记录）。
- PCM16 量化诊断（`results/apc/phase4_closed_loop_diagnostic.json`）：3 个 clip 在 sign domain 验证为 true，但 PCM16 写回/读取后为 false，说明量化边界是真实复现差异来源；不能把签名域成功当作发布 PCM16 成功。

### 1.3 消融（Table 2，Phase 5A，全量）

来源：`results/apc/tables/table2_ablation.csv`。

| 配置 | 本地 ΔPESQ [95% CI] | 论文 ΔPESQ | 本地 identity verified / 1,905 | 证据级别 |
|---|---:|---:|---:|---|
| `phase_frames8` | +0.4341 [+0.4290, +0.4391] | +0.432 | 1,902 | CONFIRMED |
| `tail_zero` | +0.2009 [+0.1965, +0.2053] | +0.201 | 1,902 | CONFIRMED |
| `header_only` | 0.0000 | 0.000 | 1,887 | CONFIRMED |
| `erasure0` | 0.0000 | 0.000 | 1,897 | CONFIRMED |
| `legacy_four` | +0.5991 [+0.5928, +0.6055] | +0.600 | 1,889 | RECONSTRUCTED_WITH_UNKNOWN_SEED_SCOPE |

合计 76,200 行；严格 use-case 与推理限制见 `submission_audit.md`。

### 1.4 QIM Δ 操作点（Table 8，Phase 5B）

来源：`results/apc/tables/table8_qim_operating_points.csv`。

| Δ | Identity PESQ | MP3 verified / 1,905 | OGG verified / 1,905 |
|---:|---:|---:|---:|
| 1.0（复用 Phase 4） | 3.8145 | 1,901 (99.79%) | 1,869 (98.11%) |
| 0.9 | 3.8781 | 1,898 (99.63%) | 1,861 (97.69%) |
| 0.8 | 3.9402 | 1,898 (99.63%) | 1,853 (97.27%) |
| 0.7 | 4.0003 | 1,897 (99.58%) | 1,844 (96.80%) |
| 0.6 | 4.0571 | 1,898 (99.63%) | 1,822 (95.64%) |
| 0.5 | 4.1101 | 1,891 (99.27%) | 1,805 (94.75%) |

Δ 越小音质越高但 OGG 验签率下降；所有新跑点 0 execution error。Δ 0.9–0.5 合计 **75,728 / 76,200** verified，472 条失败。结果只覆盖 LibriSpeech，18-corpora 与 NB profile 标为未运行/缺数据；`legacy_four` 的 seed 证据受限，不能与确认性结论等同。

## 2. WavMark 复现结果

### 2.1 模型身份

| 模型 | 来源 | 参数与文件 |
|---|---|---|
| Official WavMark | 官方 released 32-bit 权重，step 59000（HF `M4869/WavMark` revision `0ad3c7b…` 记录见原项目审计） | 2,481,712 参数；`WavMark/checkpoints/step59000_…model.pkl`，10,019,039 B，SHA256 `7a3d…3144` |
| WavMark-CV Final | 本项目从零训练，Common Voice-only Scheme B，seed 42，step 69350 | 2,481,712 参数；`WavMark/checkpoints/wavmark_cv_step_069350.pt`，34,912,130 B，SHA256 `6619…0249` |

Official 是已发布预训练模型的评估视图；WavMark-CV 是课程项目自训方案，**不是论文四数据集混合训练的 exact replication**。评估使用 32-bit 低层协议（10-bit pattern + 22-bit payload），`decoded >= 0.5` 二值化。

### 2.2 Protocol B（主比较，seed 42，四数据集各 400 hosts = 1,600 hosts）

来源：`results/wavmark/analysis/key_metrics.json`、`dataset_metrics.csv`、`attack_metrics.csv`。

| 指标 | Official | WavMark-CV Final | 差值（CV − Official，95% CI 见源文件） |
|---|---:|---:|---:|
| 攻击均值 BER（10 类，RS/TS 先平均） | **3.650%** | **6.473%** | +2.823 pp [+2.483, +3.192] |
| Clean BER | **0.727%** | **3.912%** | +3.186 pp [+2.834, +3.545] |
| 全条件均值 BER（Clean + 10 类） | **3.384%** | **6.240%** | +2.856 pp |
| 全部 raw runs Exact Rate | **68.337%** | **64.596%** | −3.740 pp [−4.938, −2.582] |
| Clean Exact Rate | **91.50%** | **76.13%** | −15.38 pp |
| 攻击均值 Exact Rate | **66.41%** | **63.64%** | −2.77 pp |
| bit-micro BER | **3.794%** | **6.490%** | +2.696 pp |
| SNR（dB，有效 n=1,597/1,600） | **37.752** | **33.865** | −3.887 dB |
| PESQ-WB（有效 n=1,563/1,600） | **4.323** | **3.659** | −0.665 |

分数据集攻击 BER（Official → CV）：AudioSet **4.904% → 10.672%**，Common Voice **2.379% → 1.114%**，FMA **5.665% → 13.648%**，LibriSpeech **1.651% → 0.459%**。CV 在 Common Voice 与 LibriSpeech 上更低，在 AudioSet/FMA 上更高；说明 CV-only 训练存在明显域差异，不能宣称全面优于 Official。

### 2.3 Protocol A 与 E03 长音频

- **Protocol A** 是 Protocol B 按 `sample_id` 嵌套抽取的 400-host 子集（每数据集 100），不是独立外部验证，不能与 B 合并当独立证据。攻击 BER：Official **3.690%**、CV **6.249%**；Exact：68.29% / 65.90%；来源 `key_metrics.json` 的 `A` 分支。
- **E03 长音频**（四数据集各 20 hosts = 80，seed 42；`no_clip` 与 `random_0_to_1s`；2,080 rows、0 failures）：
  - `no_clip` 攻击-10 BER：Official **0.452%**、CV **2.148%**；Exact：**97.31% / 89.04%**。
  - `random_0_to_1s` 攻击-10 BER：Official **0.486%**、CV **2.256%**；Exact：**96.73% / 88.27%**。
  - Host-level 质量：Global SNR **36.491 → 34.747 dB**（80/80），mean final SNR **35.425 → 33.592 dB**（80/80），PESQ **4.224 → 3.821**（79/80；1 个 host 的 PESQ `metric_failed` 缺失未插补）。
  - **重要限制**：历史 Official E03 的 config/source/per-invocation 溯源不完整，所有对比标记为 `DESCRIPTIVE_ONLY_OFFICIAL_E03_PROVENANCE_GAP`；E03 postcheck `ok=false`（26 个无效 PESQ 值），只能作描述性对比，不能当严格可比结论。来源 `e03_metrics.csv`、`e03_quality.csv`、`E03_postcheck.json`。

### 2.4 WavMark-CV 训练与验证

来源：`results/wavmark/analysis/curriculum_endpoints.csv` 与原项目 Stage 06C/06D 记录。

- 训练数据：Common Voice 27.0，候选池 1,154,927 行 / 1,699.994 h，实际采样 277,400 个 1 秒 crop，暴露 77.06 h；seed 42；从随机初始化训练。
- 优化：69,350 optimizer updates；阶段 1 `[0,3500)` 仅嵌入损失，阶段 2 `[3500,11500)` 加入攻击，阶段 3 `[11500,69350)` 降低学习率并提高攻击/生成损失权重；FP32，batch 4，RTX 4090，wall 13,929 s。
- 53 条 Arabic clips / 31 speakers 的 dev 集（与训练 speaker/source 隔离）：

| 端点 | step | Clean BER | Attack-10 BER | Clean Exact | Attack Exact | SNR | PESQ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stage 1 end | 3,500 | 0.000% | 12.358% | 100.00% | 61.32% | 23.439 dB | 2.082 |
| Stage 2 end | 11,500 | 0.000% | 0.100% | 100.00% | 97.92% | 23.280 dB | 2.166 |
| Stage 3 end | 69,350 | 0.118% | 0.820% | 96.23% | 86.04% | 35.124 dB | 3.280 |

### 2.5 CPU 推理与资源（项目已有微基准，非云 SLA）

来源：原项目 Stage 06E/部署审计与 `results/deployment/browser_acceptance_summary.json` 的同机运行记录；以下为项目记录值，硬件为共享 Xeon Gold 6330，不能当云 ECS 实测：

| 指标（4 threads，合成 1 秒音频） | Official | WavMark-CV |
|---|---:|---:|
| 1 s encode mean / decode mean | 0.459 s / 0.457 s | 0.431 s / 0.450 s |
| 1 s 端到端 mean | 0.916 s | 0.881 s |
| 峰值 RSS | 约 494 MiB | 约 499 MiB |
| 5 s / 10 s / 30 s 顺序分片总耗时 | 3.01 / 6.48 / 26.50 s | 2.56 / 5.55 / 16.11 s |

这些是共享服务器上的研究性测量，不构成任何云实例性能承诺；平台 Web 解码还有限幅偏移搜索，实际延迟会受音频与队列影响。

## 3. 平台集成验收与 W6 发布实测

- W1–W2 本地平台：19 项 pytest（含真实 APC/WavMark 往返）最终记录见 `results/deployment/pytest-junit.xml`；W1–W2 历史浏览器基线为 10 步/14 截图（`docs/images/`）。本轮最终发布版 GUI 状态和实际证据以 `results/deployment/browser_acceptance_summary.json` 为准，不把历史通过计入本轮。
- W4 本地解包冒烟（旧合成演示音，历史记录）：APC 签名/验证通过；Official BER 3.125%、CV BER 50%/low_confidence，状态明确记录为 `completed_with_decode_mismatches`（历史事实，不作为成功演示）。
- **W6 本发布包**：在全新隔离目录、三套新 CPU 环境和 CC BY 4.0 LibriSpeech 示例音频上执行真实 API smoke（37.390 s，`status=pass`）：
  - APC：签名 0.359 s、验证 0.323 s，`verified=true`；未签名原音验证 1.061 s，`verified=false`、`SIGNATURE_INVALID`。
  - Official（8.02 s）：7 段、0 skip、尾部 0.32 s；BER **0.0%**、Exact **true**、`decode_status=ok`；SNR **33.9458 dB**、PESQ **4.0079**。
  - WavMark-CV（8.02 s）：6 段编码、1 skip（SNR gate）、尾部 0.32 s；BER **0.0%**、Exact **true**、`decode_status=ok`；SNR **26.6496 dB**、PESQ **2.3195**。
  - 1.0 s 边界：两模型均 `single_fragment_no_guard=true`、1 段、0 skip、BER 0.0%、Exact true。
  - 证据：`results/deployment/clean_install_smoke.json`、`one_second_smoke.txt` 与 [clean_install_test_report.md](clean_install_test_report.md)。这些是本次发布验收结果，不替代前述 1,905/1,600/80 样本的论文复现实验语境。
- **W6.1 GUI 后 HTTP 回归（独立隔离副本，最终复跑 34.468 s，前次 38.185 s）**：`status=pass`、`algorithm_roundtrip_status=exact`。最终复跑 APC 签名 0.386 s、验证 0.314 s；未签名原音 0.925 s 返回 `SIGNATURE_INVALID`。Official BER **0.0%**、Exact **true**、SNR **33.9458 dB**、PESQ **4.0079**；WavMark-CV BER **0.0%**、Exact **true**、SNR **26.6496 dB**、PESQ **2.3195**；teacher 与登出后 401 通过。证据：`results/deployment/w61_http_smoke.json`。该结果验证本地真实 HTTP 回归，不替代云端或视觉验收；本轮未重训、未重跑论文实验。
- **W4 华为云真实运行（2026-12-25，用户提供截图文字记录；用户说明截图已在另一图像输入 ChatGPT 查看，本工作区未收到文件、未独立视觉复核）**：ECS 上实际运行的是 W4，不是 W6；单次观察，不作统计结论。
  - APC 签名 299 ms、`verified=true`，提取 `APC 课程演示：内容签名 2026`；正确验证 212 ms、`verified=true`；错误验证 1.76 s、`verified=false`、`RS_DECODE_FAILED`（RS 解码失败，不是 `SIGNATURE_INVALID`）。
  - Official（8.02 s）：6.92 s；BER **0.00%**（0/32）、Exact **100%**、SNR **33.95 dB**、PESQ **4.643**（界面标注 PESQ-WB raw MOS），闭环精确恢复成功。
  - WavMark-CV step 69350（8.02 s）：17.48 s；BER **46.88%**（15/32）、Exact **0%**、SNR **35.40 dB**、PESQ **4.637**、pattern 相似度 **0.50** < 阈值 **0.80**，未检测到可靠水印，闭环恢复未通过（失败证据保留）。
  - 真实案例页可打开：APC Phase 4 主实验 15,240 案例、verified 15,180/15,240、Identity 1,902/1,905（99.84%）、`CONDITIONAL_PASS`；E03 Official 来源链缺口保留，不视为本次云端重新执行。
  - 与 W4 本地合成音冒烟（Official BER 3.125%、CV BER 50%/low_confidence、PESQ 4.6433/4.6357）和 W6.1 本地 LibriSpeech 结果（两模型 BER 0.0%）分开记录。W4/W6 演示音频 SHA256 不同，WavMark worker/权重配置/阈值/PESQ 代码一致；详细差异与未确定原因见 [cloud_w4_acceptance_report.md](cloud_w4_acceptance_report.md) 与 `results/deployment/cloud_w4_acceptance_summary.json`。

## 4. 结论边界

1. APC 主表与 lyapunov/消融结果与论文接近，但本地 PCM16 量化边界产生少量额外失败；不宣称逐样本完全一致。
2. WavMark-CV 是 Common Voice-only 从零训练结果，不是论文四数据集配方；Protocol B 中 Official 在 AudioSet/FMA 明显更好，CV 在 Common Voice/LibriSpeech 上更低 BER。
3. E03 官方历史数据存在溯源缺口；不把它写成确认性论文复现证据。
4. 资源与耗时取决于机器和线程；本文 CPU 数据是项目记录，不是华为云性能实测。W4 云端证据是用户提供的单次功能演示（截图图片待归档/视觉复核），未做云端并发、30 秒长音频或长稳压测；W6 尚未部署到 ECS。
