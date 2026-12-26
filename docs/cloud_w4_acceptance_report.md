# 华为云 W4 真实运行证据与 W4/W6 差异分析（W6.2/W6.3）

## 1. 证据级别与边界

- 2026-12-25 用户提供华为云 W4 部署与浏览器访问结果的文字记录，并说明其来自真实截图。用户另说明真实截图已在另一个支持图像输入的 ChatGPT 对话中提供并查看；**当前工作区没有收到截图图片文件**，因此本工作区未进行图片视觉复核、OCR 或截图哈希核验，也未伪造截图归档。
- 助手没有连接、重启、修改或重新部署华为云 ECS；没有上传制品或执行 GitHub push。
- 本页记录的是 **W4 版本在华为云 ECS 上的真实运行**，不是 W6 发布版上云。W6.1 本地隔离验收仍单独记录在 [clean_install_test_report.md](clean_install_test_report.md)。
- 云端算法结果仅为单次运行观察值，不作为两个模型整体性能或优劣的统计结论。

机器可读摘要：[results/deployment/cloud_w4_acceptance_summary.json](../results/deployment/cloud_w4_acceptance_summary.json)。截图归档状态见 [docs/images/cloud-w4/README.md](images/cloud-w4/README.md)。

## 2. 云端环境（用户提供）

| 项目 | 用户提供的信息 |
|---|---|
| 云服务商 / 区域 | 华为云 / 华北-北京四 |
| 实例 | `audio-protection-ecs`，运行中 |
| 规格 | 4 vCPU / 8 GiB RAM / 80 GiB SSD |
| 操作系统 | Ubuntu 22.04.5 LTS |
| 购买费用 | 387 元，由代金券抵扣（此前用户确认） |
| 运行用户 | `audioapp`（普通服务用户） |
| 部署目录 | `/opt/audio-platform/release` |
| Python | 3.11.9 与 3.10.22 |
| 虚拟环境 | `/opt/audio-platform/release/deployment/.venv`、`APC/.venv`、`WavMark/.venv` |
| 历史失败环境 | `WavMark/.venv.failed-20261221_151651`，保留未删除 |
| 服务监听 | 仅 `127.0.0.1:8000` |
| 本次访问方式 | SSH 本地端口转发：Windows 浏览器访问 `127.0.0.1:18000` |
| 健康检查 | `status=ok`，`service=unified-audio-content-protection` |
| 资源观察 | 系统识别内存 7.4 GiB；检查时可用 6.7 GiB；根分区剩余 66 GiB |
| CPU PyTorch 版本 | 待用户提供实际终端截图后确认；W4/W6 锁文件均要求 `torch==2.5.1+cpu` |

**部署方式与未采用项：**

- systemd 查询只看到 `ces-uniagent.service`（华为云监控 Agent），未发现匹配的应用服务；不能宣称已配置开机自启动。
- 课程老师明确说明本次课程验收不要求处理备案；当前未办理备案。
- 当前通过 SSH 隧道访问，不是公开域名网站；域名、TLS、Nginx、应用 systemd 自动启动、公网 HTTP 访问均未完成或未核实。
- 两个虚拟环境路径存在且 service/health 正常是用户提供的检查结果；云端实际 checkpoint SHA256、已安装 `pesq`/`torch` 版本仍需截图或只读记录补证。

## 3. 云端实际算法运行结果（用户提供的截图记录）

### 3.1 APC 签名与闭环验证

- 耗时：299 ms；`verified=true`、`signature_status=valid`、`reason=ok`。
- `channel=phase`、`profile=wb`、`path=header`、`rs_corrected=0`。
- `payload_bits=1056`；`candidates_tried / rs_passes / sig_checks = 1 / 1 / 1`。
- `message_length_bytes=36`；提取消息：`APC 课程演示：内容签名 2026`。

### 3.2 APC 独立正确验证

- 耗时：212 ms；`verified=true`、`signature_status=valid`。
- 成功提取原始消息并通过 Ed25519 公钥验签。

### 3.3 APC 错误验证

- 耗时：1.76 s；`verified=false`、`signature_status=not_checked`。
- `error_type=RS_DECODE_FAILED`；未提取到消息；`no candidate passed RS decoding (320 tried)`。
- 这属于 Reed–Solomon 水印解码阶段失败，**不能写成 `SIGNATURE_INVALID` 或 Ed25519 签名不匹配**。

### 3.4 WavMark Official

| 项目 | 结果 |
|---|---|
| 音频 | 8.02 s，16000 Hz，单声道，PCM16 WAV |
| 嵌入与闭环恢复耗时 | 6.92 s |
| BER | 0.00%（0/32） |
| Exact Rate | 100% |
| SNR | 33.95 dB |
| PESQ（界面：PESQ-WB raw MOS） | 4.643 |
| 闭环 | 精确恢复成功 |

### 3.5 WavMark-CV Final step 69350（失败证据保留）

| 项目 | 结果 |
|---|---|
| 音频 | 8.02 s，16000 Hz，单声道，PCM16 WAV |
| 嵌入与闭环处理耗时 | 17.48 s |
| BER | 46.88%（15/32） |
| Exact Rate | 0% |
| SNR | 35.40 dB |
| PESQ（界面：PESQ-WB raw MOS） | 4.637 |
| 模式匹配度 / 阈值 | 0.50 / 0.80 |
| 检测结论 | 水印嵌入处理完成，但未检测到可靠水印，闭环恢复未通过 |

该失败是真实结果，不能删除、隐藏或改写成成功。它与 W6.1 本地 LibriSpeech 示例的 CV BER=0% 不同，原因分析见第 5 节。

### 3.6 真实案例页面

- 用户成功打开案例可视化页面。
- APC Phase 4 PCM16 主实验：1,905 条 LibriSpeech 10 秒片段 × 8 种条件 = 15,240 个案例。
- verified：15,180/15,240；60 个正样本失败，计入分母。
- Identity 验签：1,902/1,905 = 99.84%；阶段验收 `CONDITIONAL_PASS`。
- 这些是页面展示的历史实验数据，不是本次云端重新执行的实验；E03 Official 来源链缺口说明仍保留。

## 4. 与 W4 本地合成音冒烟、W6.1 本地结果的关系

| 证据 | 运行位置与版本 | 示例音频 | Official | CV |
|---|---|---|---|---|
| W4 云端真实运行（用户提供截图记录） | 华为云 ECS，W4 | 8.02 s，16 kHz 单声道 PCM16；具体 SHA 待截图/文件确认 | BER 0.00%，SNR 33.95，PESQ 4.643 | BER 46.88%，low confidence，SNR 35.40，PESQ 4.637 |
| W4 本地解包冒烟（历史记录） | 本地隔离，W4 bundle | 合成 CC0 演示音 `3cdddb…f44df` | BER 3.125%，SNR 33.9951，PESQ 4.6433 | BER 50%，low_confidence，SNR 35.5621，PESQ 4.6357 |
| W6.1 本地最终 HTTP smoke | 本地隔离，W6 发布版 | LibriSpeech 衍生音 `ee68fa…686c` | BER 0.00%，SNR 33.9458，PESQ 4.0079 | BER 0.00%，6 编码/1 skip，SNR 26.6496，PESQ 2.3195 |

三组数据不能混为同一环境或同一音频；W4 云端结果也不能证明 W6 已上云。

## 5. W4/W6 差异与 CV 云端失败分析

分析仅基于工作区已有 W4 bundle 清单/源码、W4 本地冒烟记录和 W6 发布文件，未修改算法、阈值或权重。

### 5.1 示例音频是否相同

**不同。** W4 bundle 发布的是确定性合成 CC0 演示音，W6 发布的是 LibriSpeech CC BY 4.0 衍生音：

| 版本 | SHA256 | 来源与说明 |
|---|---|---|
| W4 cloud bundle | `3cdddb3547b0daf4c6ce9ac2c2d99aeb7349075562afc7115de23ec3322f44df` | 256,684 B；8.02 s、16 kHz、单声道、PCM16；`build_cloud_bundle.py` 生成的合成三角谐波 + 固定种子噪声，非录音、非研究样本 |
| W6 发布示例 | `ee68fad899d67983740b9c3b83ea01b0eefb7d400ca2f99c8365a40a2d0e368c` | 256,684 B；同样 8.02 s、16 kHz、单声道、PCM16；由 LibriSpeech `0000_librispeech_5639-40744-0030.wav` 重采样并裁剪 |

两个文件时长、采样率、声道、字节数完全相同，但 SHA256 与内容不同。云端的 PESQ 4.643/4.637 与 W4 本地合成音冒烟的 4.6433/4.6357 高度一致，支持云端使用的是 W4 合成示例；但没有收到截图文件/云端上传音频哈希，不能做最终哈希证明。

### 5.2 输入消息是否相同

W4 bundle 冒烟脚本常量、W4 前端默认值、W6 冒烟脚本常量和 W6 前端默认值均为：

```text
11001010110100101101001011010010
```

但云端截图中的实际输入消息未在工作区可见，无法确认用户当时是否修改过 32-bit 消息，因此“实际输入消息相同”只能标为未核实。

### 5.3 权重及模型配置是否一致

W4 bundle 清单与 W6 发布配置固定了相同的权重与参数：

- Official checkpoint SHA256：`7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144`（step 59000）。
- WavMark-CV checkpoint SHA256：`6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249`（step 69350）。
- 两版本 `detection_threshold` 均为 `0.8`。
- 云端实际文件哈希未由用户提供的文字记录重新计算，因此“云端运行时权重逐字节一致”仍需只读校验或截图证据。

### 5.4 嵌入强度、阈值、预处理、量化和解码流程

W4 bundle 与 W6 发布版用于推理的代码与参数一致：

- `deployment/services/wavmark_worker.py` SHA256 同为 `9b05d0820c55a73aeef8eabc705f6f06ca768fb555d04404d6c0fb2836531092`。
- `WavMark/src/{audio,bfd,long_audio,metrics,model_wrapper}.py` 与 `stage06c/eval_model.py` 内容一致。
- 协议相同：10-bit pattern + 22-bit payload；1 s EUL（16,000 采样）；100 ms guard（1,600 采样）；`snr_min_db=20`、`max_snr_db=38`、`repeat_rule=paper_gt`、`max_extra_encodes=10`。
- 预处理相同：16 kHz 单声道、soundfile/FFmpeg 读取、PCM16 输出、峰值裁剪、受限网格/偏移解码。
- 未发现嵌入强度、模式匹配阈值、预处理、量化或解码流程的版本差异；不能把云端 CV 失败归因于改了算法或阈值。

### 5.5 PESQ 指标实现与口径

- W4 bundle 与 W6 发布的 `WavMark/src/metrics.py` SHA256 同为 `7b1bca844582102378f7501dabf0619ee784b7e635eb8e126c7885743d784d7b`。
- W4/W6 的 `cloud-wavmark.lock.txt` 哈希同为 `ec2f0bd5222591b95a3f9c0cb4120c7d32e9ba77b445e7a7da109e62bdc5196c`，均固定 `pesq==0.0.4`、`torch==2.5.1+cpu`。
- 调用均为 `pesq(16000, reference, degraded, 'wb')`，返回 raw MOS；W4 bundle 与 W6 前端指标卡均标注 `PESQ-WB raw MOS`。
- 云端实际已安装的 `pesq`/`torch` 版本与 CPU 数值环境尚待截图确认；不同音频/嵌入结果会导致 PESQ 数值不同，不能直接把 W4 4.643 与 W6 4.0079 当作实现口径差异。

### 5.6 结论（证据支持与未确定部分）

- **已确认：** W4 与 W6 发布包携带的演示音频不同；WavMark worker、权重哈希配置、阈值、长音频协议、量化和 PESQ 代码相同；W4 本地合成音冒烟本身也出现 CV `low_confidence` 和 50% BER。
- **有强支持但未哈希证明：** 云端 PESQ 4.643/4.637 与 W4 本地合成音结果几乎一致，说明云端很可能使用了 W4 合成示例；合成/非语音输入与 Common Voice 训练域差异及低 pattern 相似度（0.50）相符。
- **尚未确定：** 云端实际音频 SHA256、实际输入 32-bit 消息、云端 CPU PyTorch/`pesq` 版本和云端 checkpoint 哈希未由工作区证据确认；Official BER（云端 0% vs W4 本地合成 3.125%）与 CV BER（46.88% vs 50%）的小差异可能来自不同输入消息或 CPU 数值环境，不能仅凭现有材料断言唯一原因。
- **不是原因的证据：** 没有发现算法、WavMark-CV 权重、阈值或 PESQ 定义被修改的证据。

## 6. 截图归档与待补证据

- 预期归档目录：[docs/images/cloud-w4/](images/cloud-w4/README.md)。
- 当前工作区收到文件：**0 张**；用户说明真实截图已在另一支持图像输入的 ChatGPT 对话中查看，但本工作区未独立视觉复核，不宣称本工作区截图归档或视觉验收完成。
- 如后续需要把截图纳入仓库作为补充证据，需先遮盖公网/内网 IP、实例 ID、云账号标识、登录来源 IP、密钥路径等，再放入工作区并更新摘要、README、审计和 `RELEASE_MANIFEST.csv`；不要求重新部署 ECS。
- 仍需确认/补证（如课程后续要求）：CPU PyTorch 版本、systemd 未配置自动启动的查询记录、百度网盘分享实际下载可用性与授权；这些不影响已记录的 W4 结果，也不要求修改现有 W4 服务。
- 不需要为版本号一致在 ECS 重新部署 W6；现有 W4 部署保持不动。W6.9 远程 GitHub clone 验收已于 2026-12-26 通过，见 [remote_clone_acceptance_report.md](remote_clone_acceptance_report.md)。
