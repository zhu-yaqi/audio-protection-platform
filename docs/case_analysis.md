# 案例可视化与结果分析

本文件把已有真实实验、平台实际处理案例和前端案例页材料按“输入—参数—输出—指标—分析”整理。历史平台截图来自 W1–W2 本地验收；W6 发布目录仅替换了可公开再分发的演示音频，不修改历史案例数值和图表。

## 案例 1：APC 正确签名与闭环验证（平台在线案例）

- **输入**：10 秒、44.1 kHz、单声道 PCM16 示例音频；UTF-8 消息（演示消息长度 36–51 字节范围内）。
- **参数**：WB profile，默认 `Options()`，官方 `apcaw.sign` 后写 PCM16 WAV 并回读 `apcaw.verify`。
- **输出**：`watermarked.wav`、`original.wav`、`result.json`、原始/处理后播放器与波形/频谱；前端截图 `docs/images/03_apc_sign_result.png`、`docs/images/04_apc_charts.png`。
- **实际指标（历史本地验收，W1–W2）**：`verified=true`、`signature_status=valid`、`closed_loop_verified=true`、提取消息等于输入消息；`channel=phase`、`path=header`；历史截图记录 `rs_corrected=7`、SNR 21.84 dB、网关约 346 ms。
- **分析**：签名输出经过 PCM16 量化与回读后才发布；SNR 是官方量化/嵌入后的 PCM16 指标，不是模型训练指标。不同消息长度与音频峰值会改变具体耗时和 RS 纠错数。

## 案例 2：APC 错误验证（未签名原音与错误公钥）

- **输入**：未签名原始音频（正确服务器公钥）或带水印音频 + 错误公钥。
- **参数**：`POST /api/apc/verify`，`use_server_key=true` 或上传 32 B raw/64 hex/Ed25519 PEM 公钥。
- **输出**：HTTP 200、`verified=false`（算法结果，不是 HTTP 错误）；前端展示失败横幅、`error_type` 与候选/RS/签名检查详情；截图 `docs/images/06_apc_verify_failure.png`。
- **实际结果**：
  - Phase 1 单 clip smoke：`wrong_key_watermarked` → false（`no candidate passed RS decoding (320 tried)`）；`correct_key_original` → false（RS 57 通过、签名检查 1 次、`signature invalid`）；`correct_key_watermarked` → true。
  - 平台实际 HTTP 验收：未签名原音得到 `verified=false`、`signature_status=invalid`，`error_type` 通常为 `SIGNATURE_INVALID`；错误公钥可能导致 `RS_DECODE_FAILED`/`NOT_VERIFIED`，不保证固定为 `SIGNATURE_INVALID`。
- **分析**：错误密钥可能改变候选布局；验证器返回 false 的细分错误类型应作为诊断信息，而不是判定流程失败的 HTTP 错误。

## 案例 3：APC 鲁棒性与量化边界

- **输入**：LibriSpeech test-clean 1,905 条 10 秒 clips；8 个条件（identity、MP3 128k、OGG 128k、FLAC、resample 16k、low-pass 8k、tail zero 10%/20%）。
- **参数**：Phase 4 PCM16 协议；官方 `verify`，固定 WB/默认 Options。
- **实际结果**：总体验签 **15,180 / 15,240 = 99.61%**（论文 15,185/15,240）；OGG 128k 最低 **1,869/1,905 = 98.11%**；FLAC 与 identity bit-exact；identity PESQ 3.8145、STOI 0.99596、SNR 21.317 dB。完整表见 `results/apc/tables/table1_verification_rate.csv`、`table1_quality_vs_paper.csv`，图见 `results/apc/figures/fig02_qim_delta_vs_rates_axes_fixed.png` 和 `docs/images/10_cases_apc.png`。
- **失败诊断**：3 个 clip 在 sign domain 验证成功但 PCM16 写回后失败（`results/apc/phase4_closed_loop_diagnostic.json`），说明量化边界是主要误差来源之一；另有少量 OGG 失败。不能把签名域通过当作最终 WAV 通过。
- **分析**：复现结果与论文总体接近，但存在少量样本级差异；本地 LSD 计算口径与论文不同，不逐项等同。

## 案例 4：APC 负控制（错误公钥 / 未签名原音）

- **输入**：Phase 5A 五个配置；wrong-key 与 unsigned 控制。
- **参数**：1,905 clips；每个配置 wrong-key 15,240 次、unsigned 1,905 次；Phase 4B 候选另计。
- **实际结果**：Phase 5A **85,725** 次调用、0 accepted、0 execution error；Phase 4/4B 的 wrong-key 0/15,240、unsigned 0/1,905；逐 Δ 负控制（Phase 5B）为 **NOT_RUN**。来源 `results/apc/tables/negative_controls_summary.csv`，图 `docs/images/10_cases_apc.png` 中负控制卡。
- **分析**：零接受率支持安全控制设计；但汇总表存在个别聚合标签问题，且重复攻击/同源 clip 使合并 CI 只能描述性使用，不能宣称统计独立重复证明。

## 案例 5：WavMark Official 8.02 秒平台往返（历史本地验收）

- **输入**：8.02 秒、16 kHz 单声道示例音频；32-bit 消息 `11001010110100101101001011010010`（10-bit pattern + 22-bit payload）。
- **参数**：`official` step 59000 权重；`embed_repeated` 7 分片，guard 1,600 采样；闭环解码。
- **输出**：16 kHz PCM16 WAV、BER/Exact、SNR/PESQ、分片/尾部信息、播放器和图表；截图 `docs/images/07_wavmark_encode_result.png`、`08_wavmark_charts.png`、`09_wavmark_decode_result.png`。
- **实际结果（W1–W2 历史本地测试，使用原研究示例音频）**：7 片段全部嵌入、0 skip、尾部 0.32 秒保持原样、覆盖率 87.28%；闭环 `decode_status=ok`、BER **0.00%**、Exact Rate **100.0%**、SNR **36.85 dB**、PESQ **4.159**。来源原 `local_deployment_guide.md` 记录；发布包不包含该旧示例音频，改用 CC BY 4.0 LibriSpeech 示例另测。
- **分析**：单次示例的 32 位完全一致只说明该输入/参数组合闭环成功，不代表所有音频、所有攻击或论文群体 BER=0。

## 案例 6：WavMark-CV Final 8.02 秒平台往返（历史本地验收）

- **输入**：同案例 5 的 8.02 秒音频与消息（历史本地测试）。
- **参数**：`wavmark_cv` step 69350，正式协议元数据与 SHA256 校验通过；同样长音频协议。
- **实际结果（历史本地）**：7 片段、0 skip、尾部 0.32 秒；闭环 `ok`、BER **0.00%**、Exact **100.0%**、SNR **34.82 dB**、PESQ **3.789**；Pytest 的真实往返同样通过（`results/deployment/pytest-junit.xml` 汇总）。
- **分析**：CV Final 能完成闭环，但这是自训模型，不是论文四数据集协议的精确复现；其整体攻击鲁棒性仍弱于 Official（见案例 7）。

## 案例 7：WavMark Official vs CV 的 Protocol B 群体差异

- **输入**：1,600 hosts（AudioSet、Common Voice、FMA、LibriSpeech 各 400；seed 42）；每个 host 一次编码，10 攻击 + clean。
- **参数**：Protocol B，32-bit 低层消息，阈值 0.5；13 raw conditions。
- **实际结果**：攻击均值 BER Official **3.650%**、CV **6.473%**；Exact 68.337% vs 64.596%；SNR 37.752 vs 33.865 dB；PESQ 4.323 vs 3.659。分数据集攻击 BER（Official → CV）：AudioSet 4.904 → 10.672%，Common Voice 2.379 → 1.114%，FMA 5.665 → 13.648%，LibriSpeech 1.651 → 0.459%（来源 `results/wavmark/analysis/key_metrics.json`、`attack_metrics.csv`、`dataset_metrics.csv`）。
- **图**：`docs/images/11_cases_wavmark.png`、`results/wavmark/figures/fig01_dataset_ber_exact_protocol_B.png`、`fig02`、`fig03`。
- **分析**：CV 在训练域相近的 Common Voice 和 LibriSpeech 上 BER 更低，但在 AudioSet/FMA 上明显退化；这是域差异/训练数据覆盖的真实表现，不应当宣称 CV 普遍更优。

## 案例 8：WavMark E03 长音频（仅描述性）

- **输入**：80 hosts（四数据集各 20），seed 42；两种 clip setting（`no_clip`、`random_0_to_1s`），2,080 rows。
- **参数**：10-bit pattern + 22-bit payload，guard 1,600 采样，SNR>38 dB 重复上限 10 次，BFD step 800、batch 32、`paper_best`。
- **实际结果**：
  - `no_clip` 攻击-10 BER Official **0.452%**、CV **2.148%**，Exact 97.31% vs 89.04%。
  - `random_0_to_1s` BER **0.486%** vs **2.256%**，Exact 96.73% vs 88.27%。
  - Host-level SNR 36.491 → 34.747 dB；PESQ 4.224 → 3.821（79/80，1 个 host `metric_failed` 未插补）。
- **限制**：Official E03 历史 config/source/per-invocation 溯源不完整；`E03_postcheck.json` 为 `ok=false`（26 个无效 PESQ 值），因此只能作描述性对比；信息来源 `results/wavmark/analysis/e03_metrics.csv`、`e03_quality.csv`、`E03_postcheck.json` 和 `docs/images/12_cases_figures.png`/图 05、06。
- **分析**：E03 与 Web 平台的分片/尾部处理相关但不是同一实现路径（Web 解码是有界偏移搜索，不是完整离线 BFD），不能把离线 E03 结果当 Web 逐次响应保证。

## 案例 9：前端案例页与可视化（真实本地截图）

- **输入/操作**：管理员/老师登录后切换到案例可视化页，前端读取鉴权 `/api/cases` 和 8 张受保护 PNG。
- **输出**：APC 验签率/质量/故障表、WavMark Protocol B/E03 对比表、8 张真实图表；截图 `docs/images/10_cases_apc.png`、`11_cases_wavmark.png`、`12_cases_figures.png`，验收摘要 `results/deployment/browser_acceptance_summary.json`。
- **分析**：案例数据为历史只读快照；E03 免责声明与来源缺口已在前端声明。页面不展示未运行实验（如 H1、部分 Phase 5B control），避免把空结果当作已验证结论。
