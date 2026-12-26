# 系统架构

## 1. 组件与隔离边界

```text
浏览器（原生 HTML/CSS/JS，同源 Cookie）
  │
  ▼
FastAPI 网关（deployment/.venv，Python 3.11.9）
  │ 鉴权 / 上传承载保护 / 限流 / 信号量 / 超时 / 结果 TTL / 脱敏日志
  ├── 子进程 ──> deployment/services/apc_worker.py
  │              APC/.venv（Python 3.11.9，独立 apcaw 1.0.0 源码）
  │              官方 apcaw.sign / verify + 官方 PCM16 闭环
  └── 子进程 ──> deployment/services/wavmark_worker.py
                 WavMark/.venv（Python 3.10.22，torch 2.5.1+cpu）
                 load_eval_model + 1 秒推理 + embed_repeated + 有界解码
```

三套环境完全独立，不共享 site-packages，不复制现有 Conda 环境。每次请求按需启动 worker 子进程；网关不持有模型对象。所有模型推理强制 `CUDA_VISIBLE_DEVICES=""`。

## 2. APC 处理流程

1. 上传音频与 UTF-8 消息（1–159 字节），校验扩展名、大小、时长。
2. APC worker 使用官方 I/O 将音频归一化为 44.1 kHz 单声道 PCM16。
3. 调用官方 `apcaw.sign(..., profile=WB, options=Options())`。
4. 量化写为 PCM16 WAV，再回读并调用官方 `apcaw.verify` 闭环；仅当提取消息一致才发布 `watermarked.wav`。
5. 私钥只由 APC worker 读取；网关只传路径，不读取内容，不把私钥放入响应/日志。

APC 没有神经网络权重；新部署由 `init` 在本机生成 Ed25519 演示 keypair。

## 3. WavMark 处理流程

- 模型：`official`（Official WavMark step 59000）与 `wavmark_cv`（WavMark-CV Final step 69350）。加载时校验权重 SHA256；CV 额外校验 formal metadata、step 69350 和参数量 2,481,712。
- 输入归一化为 16 kHz 单声道，输出 PCM16 WAV。
- 32-bit 消息 = 10-bit pattern + 22-bit payload。
- 长音频复用 `src.long_audio.embed_repeated`：1 秒 EUL（16,000 采样）+ 100 ms guard（1,600 采样）；首遍 SNR <20 dB 跳过、>38 dB 重复，最多额外 10 次；不足一个完整分片的尾部保持原样并如实报告。
- 1.0–1.1 秒单片段采用 guard=0 单 EUL；不足 1 秒拒绝；任意长度都不会直接送入 1 秒模型。
- Web 解码在编码分片网格上进行，有参考消息时对首片段作有限范围（800 采样步长）偏移搜索，并复用 `aggregate_candidates`；这不是离线全窗口 BFD。
- 指标：BER/Exact 基于 PCM16 回读闭环解码；SNR/PESQ 在嵌入数组上计算并返回状态/原因。

## 4. 账号与资源控制

- 仅 `admin` 与 `teacher` 两个本地账号，权限相同；无公开注册。
- 密码 PBKDF2-HMAC-SHA256（260,000 次）；Cookie 为 HMAC-SHA256 签名的 HttpOnly/SameSite=Lax 会话，默认 8 小时。
- 登录按 IP 8 次/60 秒，API 按用户 120 次/60 秒；单 Uvicorn worker 是进程内限流生效前提。
- 网关在 multipart 解析前做认证与总字节数/30 秒接收保护；APC 单文件 12 MiB、WavMark 20 MiB，时长最长 30 秒。
- APC 并发 1、WavMark 并发 1；2 核模板 APC 1/WavMark 2 线程，4 核模板 APC 2/WavMark 4 线程。
- 请求使用独立 UUID 工作目录，产物只保留白名单文件（`original.wav`、`watermarked.wav`、`result.json`），TTL 1 小时，每 300 秒清理；磁盘剩余低于 512 MiB 时拒绝新算法任务。

## 5. 安全与运维要点

- 仅绑定 `127.0.0.1`；不自动启用公网监听、Nginx、systemd 或云资源。
- 运行时文件 0600、runtime 目录 0700；异常日志只记类型与 request id，避免路径泄漏。
- `scripts/start.sh` / `stop.sh` 使用 `deployment/scripts/cloud_run.py` 的 pidfd 生命周期管理，不按 PID 猜测或杀进程；若本机 Python 缺少 pidfd 接口，后台启动/停止会安全拒绝，可改用 `scripts/start.sh --foreground`。
- 生产配置见 `deployment/config/app.tunnel.example.json` 与 `app.website.example.json`；云端模板始终回环、关闭 `/api/docs`，website 模式强制 Secure Cookie。

## 6. 部署路径与数据流

`setup_cpu.sh` 依次复用 `cloud_setup.py`（三独立 venv + 离线 wheelhouse）、`cloud_configure.py`（配置生成）、`cloud_validate.py`（精确版本/锁/CPU torch/源码来源/模型 SHA 校验）和 `cloud_init.py`（复用 `init_local.py` 生成随机账号和 APC 密钥）。所有运行态文件写入 `deployment/.runtime/`，不进入 Git。
