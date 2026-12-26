# 统一内容保护平台 — API 参考

- 本地基础地址：`http://127.0.0.1:8000`
- 发布版配置关闭交互式 `/api/docs`（`enable_docs=false`）；本文件是随仓库提供的 API 参考。
- 全部 API 返回 UTF-8 JSON（音频/图片/公钥下载接口除外）；时间为毫秒字段 `*_ms`，秒字段 `*_seconds`。
- 适用实现：`deployment/api/app.py`（FastAPI 0.168.3）、`deployment/services/{apc,wavmark}_worker.py`。

## 1. 通用约定

### 1.1 登录与 Cookie

- 除 `GET /api/health`、`POST /api/auth/login`、`POST /api/auth/logout` 外，所有 `/api/*` 路由都要求有效登录 Cookie。
- Cookie 名默认 `wcp_session`，值为 HMAC-SHA256 签名的无状态令牌（含用户名、角色、签发/过期时间）；属性 `HttpOnly; SameSite=Lax; Path=/`，`Secure` 由 `session.cookie_secure` 控制（隧道模式 `false`，website 模式 `true`）。
- 仅支持配置的 `admin`（管理员）与 `teacher`（老师）账号；**无注册路由**，不存在公开注册 API。
- 浏览器同源调用由 Cookie 自动认证；跨站请求不会携带 `SameSite=Lax` POST Cookie，服务端不启用 CORS。

### 1.2 统一错误结构

非 2xx 响应统一为：

```json
{
  "status": "error",
  "error_type": "AUDIO_TOO_SHORT",
  "error_message": "音频过短：0.500 秒；WavMark 至少需要 1.0 秒（16 kHz 下 16000 采样）",
  "request_id": "4f2c0a9b7c1d4e53a9f6d6f9a0b1c2d3"
}
```

响应头包含 `X-Request-ID` 与 `X-Process-Time-Ms`。错误响应不会包含服务器绝对路径、堆栈、私钥、密码或上传文件原文。

**重要：算法失败不一定是 HTTP 错误。** `POST /api/apc/verify` 的 `verified=false` 与 `POST /api/wavmark/decode` 的 `decode_status=low_confidence` 都是处理完成（HTTP 200）的算法结果，HTTP 错误仅用于请求无效、鉴权、限流、超时、后端不可用等。

| `error_type` | HTTP | 触发场景 |
|---|---:|---|
| `AUTH_REQUIRED` | 401 | 未登录、Cookie 无效/过期/角色变更 |
| `AUTH_INVALID_CREDENTIALS` | 401 | 用户名/密码错误（不区分账号是否存在） |
| `RATE_LIMITED` | 429 | 登录（按 IP）或 API（按用户）滑动窗口超限；带 `Retry-After` |
| `BUSY` | 503 | 服务并发队列等待超时；带 `Retry-After` |
| `TIMEOUT` | 504 | APC 超过 30 s 或 WavMark 超过 180 s；子进程组已终止并清理工作目录 |
| `UPLOAD_TOO_LARGE` | 413 | 请求体或文件流超过服务大小上限（APC 12 MiB / WavMark 20 MiB） |
| `UNSUPPORTED_MEDIA` | 415 | 音频扩展名不在白名单 |
| `INVALID_REQUEST` | 422 | 缺少必填字段（如 `audio`）、表单/JSON 类型错误 |
| `INVALID_AUDIO` | 422 | 音频解码失败、空音频、损坏、包含 NaN/Inf |
| `AUDIO_TOO_SHORT` | 422 | WavMark 重采样后 <1.0 s；APC 样本数不足以承载签名载荷 |
| `AUDIO_TOO_LONG` | 422 | 超过配置的时长上限（默认两者均 30 s） |
| `INVALID_MESSAGE` | 422 | APC 消息类型/空/NUL；WavMark 消息不是 32 位 0/1 |
| `MESSAGE_TOO_LONG` | 422 | APC 消息超过 159 UTF-8 字节 |
| `PUBLIC_KEY_REQUIRED` | 422 | APC 验证未上传公钥且 `use_server_key=false` |
| `INVALID_PUBLIC_KEY` | 422 | 公钥不是合法 32 B raw / 64 hex / Ed25519 SPKI PEM，或文件 >32 KiB/为空 |
| `INVALID_MODEL` | 422 | WavMark `model` 不是 `official` / `wavmark_cv` |
| `SIGN_FAILED` | 422/500 | APC 嵌入或写盘闭环失败（未发布输出） |
| `SERVICE_KEY_UNAVAILABLE` | 503 | 服务器 APC 演示密钥/公钥未初始化 |
| `MODEL_UNAVAILABLE` | 503 | WavMark 权重文件缺失或 Python 环境不可用 |
| `MODEL_LOAD_FAILED` | 503 | 模型加载失败、SHA256 不匹配、CV step/protocol 元数据不符 |
| `ENCODE_FAILED` | 422/500/503 | WavMark 编码失败（如输出非法、模型异常） |
| `ENCODE_SKIPPED_LOW_SNR` | 422 | 所有片段首遍 SNR 均低于协议阈值 20 dB，未生成有效水印音频 |
| `DECODE_FAILED` | 422/500 | 解码异常或无法聚合（输入过短在更早阶段返回 `AUDIO_TOO_SHORT`） |
| `CASES_UNAVAILABLE` | 500/503 | 案例数据未生成/读取失败 |
| `NOT_FOUND` | 404 | 路由、artifact、受保护图片/示例不存在或文件名不合法 |
| `METHOD_NOT_ALLOWED` | 405 | 方法不允许 |
| `SERVICE_UNAVAILABLE` / `SERVICE_ERROR` | 503/500 | 子进程环境/脚本缺失、子进程异常退出、返回非法结果 |
| `APC_INTERNAL_ERROR` / `WAVMARK_INTERNAL_ERROR` / `INTERNAL_ERROR` | 500 | 未预期内部异常（客户端仅得到通用信息） |

### 1.3 上传与音频约束

- 音频字段名统一为 `audio`，multipart 上传；扩展名白名单：`.wav .flac .mp3 .ogg .opus .aif .aiff .m4a .aac`（配置可改；内容类型不轻信，后端实际解码验证）。
- 大小上限：APC `apc_max_upload_bytes=12 MiB`；WavMark `wavmark_max_upload_bytes=20 MiB`；超限在读取文件流时立即中止并清理。
- 时长：APC ≤30 s；WavMark 1.0–30.0 s（按重采样后 16 kHz 采样数判断）。尾部不足一个分片协议的部分允许存在并保持原样。
- 归一化：APC 由官方 I/O 降混（声道均值）并用 SciPy 多相重采样至 44.1 kHz；WavMark 读取后按文件类型决定 mono（MP3 均值、其余首声道），重采样至 16 kHz 并输出 PCM16 WAV。响应中 `audio.input.reader/mono_mode/resample_method/notices` 记录实际路径。
- 所有响应里的 `files.*` 都是相对 URL（如 `/api/artifacts/{id}/watermarked.wav`）；访问这些 URL 也需要同一登录 Cookie，并支持 `?download=1` 强制 `Content-Disposition: attachment`。
- 每个 `artifact_id` 默认保留 1 小时（`limits.artifact_ttl_seconds`），过期自动清理；`result.json` 即该次 API 响应（去掉无、含 `files` URL 等公共字段），不含路径/秘密。

### 1.4 通用响应字段

所有 `/api/*` 响应（含上传/处理）响应头有 `X-Request-ID`、`X-Process-Time-Ms`、安全头（`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、CSP 等）。

处理类接口公共字段：

| 字段 | 类型 | 含义 |
|---|---|---|
| `status` | string | 顶层处理状态：成功处理为 `"ok"`；失败见第 1.2 节错误结构 |
| `operation` | string | `sign` / `verify` / `encode` / `decode` |
| `request_id` / `artifact_id` | string | 32 位十六进制 ID，同一请求相同；用于 artifact URL |
| `elapsed_ms` | number | 网关端到端耗时（含排队、读文件、子进程、结果落盘，毫秒） |
| `worker_elapsed_ms` | number | worker 内耗时（毫秒） |
| `files` | object | `original_wav`（归一化输入 PCM16 WAV）、`watermarked_wav`（仅 sign/encode）、`result_json` 的受保护 URL |

`visualization` 公共结构（由 worker 对实际音频数组计算）：

```json
{
  "original": {                       // 或 verify/decode 使用 "input"
    "sample_rate": 44100,
    "samples": 441000,
    "duration_seconds": 10.0,
    "peak": 0.985,
    "rms": 0.071,
    "waveform": {"min": [-0.1, "..."], "max": [0.1, "..."], "rms": [0.02, "..."]},
    "spectrum": {"freq_hz": [0.0, "..."], "magnitude_db": [-23.4, "..."]}
  },
  "watermarked": { "...": "仅 sign/encode 提供，结构同上" }
}
```

- `waveform` 默认 360 个时间桶，每桶真实 min/max/RMS，前端按峰值自适应或按两音频共同峰值缩放绘制。
- `spectrum` 默认 128 个线性频率桶，基于 Hann 窗短时 FFT 平均功率换算 dB；不是伪造的示意数据。
- 响应里的 `audio.input` 保留原始采样率/声道、归一化采样数/时长、读取器（`soundfile`/`ffmpeg`）、重采样方法、提示（`notices`）等，不包含服务器文件路径。

## 2. 认证接口

### `GET /api/health`

- 鉴权：否。响应：`{"status":"ok","service":"unified-audio-content-protection"}`；不含应用状态/模型/密钥信息。

### `POST /api/auth/login`

- 鉴权：否；按客户端 IP 限流（默认 8 次/60 s，超限 429 `RATE_LIMITED` + `Retry-After`）。
- 请求体（`application/json`）：

```json
{"username": "admin", "password": "本地随机密码"}
```

- 成功 200：

```json
{
  "status": "ok",
  "user": {"username": "admin", "role": "admin", "role_label": "管理员"}
}
```

- 响应头 `Set-Cookie: wcp_session=...; HttpOnly; Max-Age=28800; Path=/; SameSite=lax`（云端 config `cookie_secure=true` 时带 `Secure`）。
- 失败：401 `AUTH_INVALID_CREDENTIALS`，不区分用户名不存在或密码错误。无 CSRF Token（同源 SPA + SameSite=Lax；云端使用 Nginx 限制与 TLS）。

### `POST /api/auth/logout`

- 清除 Cookie，200 `{"status":"ok"}`；幂等，无需登录。不会使服务端已签发的无状态令牌在过期前全部失效（未实现黑名单/会话撤销列表）。

### `GET /api/auth/me`

- 需登录。200：

```json
{"status":"ok","authenticated":true,"user":{"username":"teacher","role":"teacher","role_label":"老师"}}
```

## 3. 平台状态与案例

### `GET /api/status`

- 需登录；返回平台状态、当前用户、APC/模型可用性、限制。**不返回**服务器路径、密钥/账号文件名或完整配置。

```json
{
  "status": "ok",
  "service": "Unified Audio Content Protection Platform",
  "version": "1.0.0",
  "user": {"username": "admin", "role": "admin", "role_label": "管理员"},
  "apc": {
    "available": true, "key_ready": true,
    "algorithm": "APC (Asymmetric Phase Coding Audio Watermarking)",
    "core_version": "apcaw 1.0.0", "requested_profile": "wb",
    "message_max_bytes": 159, "max_duration_seconds": 30.0
  },
  "wavmark": {
    "available": true,
    "models": [
      {"key":"official","display_name":"Official WavMark","description":"...","step":null,"sha256":"7a3d...3144","available":true},
      {"key":"wavmark_cv","display_name":"WavMark-CV Final step 69350","description":"...","step":69350,"sha256":"6619...0249","available":true}
    ],
    "min_duration_seconds": 1.0, "max_duration_seconds": 30.0,
    "message_bits": 32, "pattern_bits": 10, "payload_bits": 22,
    "detection_threshold": 0.8
  },
  "cases_available": true,
  "limits": {"...": "见 GET /api/status 实际响应；与 config 中公开限制一致"}
}
```

### `GET /api/cases`

- 需登录；返回 `config/cases_data.json`（schema `deployment-cases-v1`）。

顶层：`schema`、`generated_at`、`disclaimer`、`samples`（3 个 demo 文件来源与 SHA256）、`apc`、`wavmark`、`sources`（21 个真实源文件及 SHA256）。
`apc`：`title`、`badge`、`subtitle`、`overview_cards[]`、`verification_rows[]`（8 条件验签率）、`quality_rows[]`、`cases[]`（成功/失败验签卡片）、`figures[]`（4 张图，`src` 为 `/api/cases-assets/...`）。
`wavmark`：`title`、`badge`、`protocol`、`subtitle`、`overview_cards[]`、`model_comparison[]`、`attack_rows[]`、`e03_rows[]`、`demo`、`figures[]`（4 张图）。
`figures[].src` 指向的图片需要登录访问；图片均为从既有实验结果只读复制的 PNG，来源与 SHA256 同时写入 JSON。

### `GET /api/cases-assets/{filename}`

- 需登录；仅允许 `[A-Za-z0-9_.-]+\.(png|jpg|jpeg|svg|webp)` 且文件必须实际存在于 `deployment/frontend/assets/cases/`；支持 `image/*` 响应。用于案例页 8 张真实图。未登录 401，不存在/穿越 404。

### `GET /api/samples/{filename}`

- 需登录；仅允许 `[A-Za-z0-9_.-]+\.(wav|mp3|flac|ogg)` 且存在于 `deployment/frontend/assets/samples/`；返回 `audio/wav`（当前 3 个均为 PCM16 WAV）供“使用示例音频”按钮用 `fetch` 载入。未登录 401。

## 4. APC 接口

APC 后端固定 `WB` profile、默认 `Options()`，不开放 legacy/resync/seed 参数。算法核心为 `APC/upstream/apcaw-python/src/apcaw` 官方 API（`sign`、`verify` 与官方 I/O），不修改官方实现。

### `GET /api/apc/info`

- 需登录。200：

```json
{
  "status": "ok",
  "available": true,
  "requested_profile": "wb",
  "message_max_bytes": 159,
  "max_duration_seconds": 30.0,
  "public_key_available": true,
  "public_key_hex": "64 位十六进制字符串（若公钥为 raw 32 B）",
  "public_key_sha256": "公钥文件字节的 SHA-256"
}
```

公钥是公开信息；接口绝不返回私钥。

### `GET /api/apc/public-key`

- 需登录；返回 32 B raw 公钥文件（`application/octet-stream`，`Content-Disposition: attachment; filename="apc-demo-public-key.bin"`）。缺失时 503 `SERVICE_KEY_UNAVAILABLE`。

### `POST /api/apc/sign`

- 需登录；`multipart/form-data`：`audio` 文件（必填）、`message` 文本（必填，UTF-8 1–159 字节，不含 NUL）。
- 处理：归一化（降混均值、重采样 44.1 kHz）→ 原音写 PCM16 归一化播放文件 → 官方 `sign()` → 量化 PCM16 写 `watermarked.wav` → 回读并官方 `verify()` 闭环检查（消息必须一致且 `verified=true`）→ 通过才发布；否则 422 `SIGN_FAILED` 且不发布水印文件。
- 成功 200 示例（字段值与消息/音频有关）：

```json
{
  "status": "ok",
  "operation": "sign",
  "sign_status": "signed",
  "closed_loop_verified": true,
  "verified": true,
  "message": "APC 课程演示：内容签名 2026",
  "message_hex": "415043...",
  "message_utf8_valid": true,
  "message_length_bytes": 36,
  "input_message_utf8_valid": true,
  "signature_status": "valid",
  "error_type": null,
  "error_message": null,
  "requested_profile": "wb",
  "profile": "wb",
  "channel": "phase",
  "path": "header",
  "rs_corrected": 7,
  "payload_bits": 1056,
  "candidates_tried": 1,
  "rs_passes": 1,
  "sig_checks": 1,
  "reason": "ok",
  "metrics": {"snr_db": 21.84},
  "audio": {
    "input": {"original_sample_rate": 44100, "original_channels": 1, "normalized_sample_rate": 44100, "normalized_channels": 1, "normalized_samples": 441000, "normalized_duration_seconds": 10.0, "peak": 0.98, "rms": 0.07, "notices": ["..."]},
    "output": {"sample_rate": 44100, "channels": 1, "subtype": "PCM_16", "samples": 441000, "duration_seconds": 10.0, "clipping_samples": 0, "bytes": 882044}
  },
  "visualization": {"original": {"...": "..."}, "watermarked": {"...": "..."}},
  "worker_elapsed_ms": 105.0,
  "elapsed_ms": 275.0,
  "request_id": "32位hex",
  "artifact_id": "32位hex",
  "files": {
    "original_wav": "/api/artifacts/32位hex/original.wav",
    "watermarked_wav": "/api/artifacts/32位hex/watermarked.wav",
    "result_json": "/api/artifacts/32位hex/result.json"
  }
}
```

主要字段说明：

| 字段 | 说明 |
|---|---|
| `sign_status` | 成功固定 `"signed"` |
| `verified` / `closed_loop_verified` | 写盘后官方验证结果；签名成功时均为 `true` |
| `message` / `message_hex` | 闭环提取出的消息文本/字节；`message_utf8_valid` 表示是否合法 UTF-8 |
| `signature_status` | 签名成功固定 `"valid"` |
| `channel` / `path` | 官方成功通道（`phase`/`magnitude`）与路径（`header`/`search`） |
| `rs_corrected` / `payload_bits` | 官方 RS 纠错符号数与该次接受载荷位数 |
| `candidates_tried` / `rs_passes` / `sig_checks` | 官方搜索计数 |
| `reason` | 官方 `VerifyResult.reason`，成功为 `"ok"` |
| `metrics.snr_db` | 归一化原始 PCM16 回读 vs 水印 PCM16 回读的简单 SNR（dB），零残差等不可计算时为 `null` |
| `audio.output.clipping_samples` | 量化前超出 `[-1, 32767/32768]` 被裁剪的采样数 |

错误情况：消息为空/含 NUL `INVALID_MESSAGE`；>159 字节 `MESSAGE_TOO_LONG`；音频过短 `AUDIO_TOO_SHORT`；非音频/损坏 `INVALID_AUDIO`；超时长 `AUDIO_TOO_LONG`；扩展名不支持 `UNSUPPORTED_MEDIA`；超大小 `UPLOAD_TOO_LARGE`；私钥缺失 `SERVICE_KEY_UNAVAILABLE`；闭环失败 `SIGN_FAILED`（不发布）。

### `POST /api/apc/verify`

- 需登录；`multipart/form-data`：
  - `audio` 文件（必填）；
  - `public_key` 文件（可选；≤32 KiB；32 B raw / 64 hex 文本 / Ed25519 SPKI PEM；若提供则优先于服务器公钥）；
  - `use_server_key` 布尔（可选，默认 `false`；`true` 时使用服务器演示公钥）。
  - 二者至少一个：提供了 `public_key` 文件则用它；否则 `use_server_key=true` 使用服务器公钥；否则 422 `PUBLIC_KEY_REQUIRED`。
- 验证是正常算法输出：HTTP 200 时 `verified` 为 `true` 或 `false`（字段 `status` 仍为 `"ok"`）。失败时：
  - `error_type`: `SIGNATURE_INVALID`（提取到候选但 Ed25519 验签失败，例如未签名原音/错误签名）、`RS_DECODE_FAILED`（无候选通过 RS 或长度字段不一致）、`AUDIO_TOO_SHORT`、`HEADER_INVALID`、`NOT_VERIFIED`；
  - `error_message`：面向页面的中文说明；`reason`：官方英文原始原因；
  - `signature_status`: `valid`（`verified=true`）、`invalid`（官方原因以 `signature invalid` 开头）、`not_checked`（未进入签名校验，例如公钥错误导致 layout/RS 不通过）；
  - `message` / `message_hex` / `message_utf8_valid` 为 `null`（未验证通过不会发布未验签消息；若 `verified=true` 但消息不是合法 UTF-8，则 `message_utf8_valid=false` 并用替换字符显示）。
- 成功 200 响应包含：`status`、`operation:"verify"`、`verified`、`message`、`message_hex`、`message_utf8_valid`、`requested_profile`、`profile`、`signature_status`、`error_type`、`error_message`、`channel`、`path`、`rs_corrected`、`payload_bits`、`candidates_tried`、`rs_passes`、`sig_checks`、`reason`、`verify_seconds`、`audio.input`、`visualization.input`（单音频）、`worker_elapsed_ms`、`elapsed_ms`、`request_id`、`artifact_id`、`files`（`original_wav`、`result_json`）。`profile` 失败时也返回请求的 `"wb"`；`channel`/`path` 失败为 `null`。
- 错误请求：无公钥/未选服务器公钥 `PUBLIC_KEY_REQUIRED`；公钥格式非法或过大/为空 `INVALID_PUBLIC_KEY`；音频无效 `INVALID_AUDIO`；超时长 `AUDIO_TOO_LONG`；超大小 `UPLOAD_TOO_LARGE`；非支持扩展名 `UNSUPPORTED_MEDIA`。
- 注意：错误公钥同时改变由公钥派生的布局 seed，因此可能表现为 `RS_DECODE_FAILED` + `signature_status:"not_checked"`；这仍是正确拒绝，不表示实现异常。

## 5. WavMark 接口

模型与协议：

- `official` = Official WavMark，官方 step 59000 权重，SHA256 `7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144`。
- `wavmark_cv` = WavMark-CV Final step 69350，SHA256 `6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249`；加载器 `load_eval_model("final", ...)` 校验 step=69350、正式协议元数据、参数量 2,481,712。
- 消息严格 32 位 0/1（忽略空白后必须恰好 32 字符，至少允许 0/1）；前 10 bit 为 pattern、后 22 bit 为 payload。
- 协议 `wavmark_long_audio_paper10_22`：1 秒 EUL（16,000 采样）+ 100 ms guard（1,600 采样，标准分片）；首遍 SNR <20 dB 跳过；>38 dB 重复嵌入，最多额外 10 次（`repeat_rule="paper_gt"`，`max_extra_encodes=10`）。任意长度都不会直接送入底层 1 秒模型。
- 1.0–1.1 秒单片段：无后续块，使用 `guard_samples=0` 的单 EUL（复用 `embed_repeated`），尾部不足 1.1 秒的余量保持原样；≥1.1 秒使用标准 guard=1600。
- 输出统一 16 kHz 单声道 PCM16 WAV；SNR/PESQ 由现有 `src.metrics` 在嵌入数组上计算；BER/Exact Rate 基于返回 PCM16 WAV 回读后的闭环解码（encode）或输入解码（decode）。

### `GET /api/wavmark/models`

- 需登录。200：

```json
{
  "status": "ok",
  "models": [
    {"key":"official","display_name":"Official WavMark","description":"Official released 32-bit checkpoint (step 59000).","step":null,"sha256":"7a3d...3144","available":true},
    {"key":"wavmark_cv","display_name":"WavMark-CV Final step 69350","description":"From-scratch Common Voice-only baseline, final formal checkpoint.","step":69350,"sha256":"6619...0249","available":true}
  ],
  "default": "official",
  "message_bits": 32, "pattern_bits": 10, "payload_bits": 22,
  "detection_threshold": 0.8
}
```

不包含 checkpoint 绝对路径。

### `POST /api/wavmark/encode`

- 需登录；`multipart/form-data`：`audio` 文件（必填）、`message` 32-bit 字符串（必填）、`model`（`official` 或 `wavmark_cv`，默认 `official`）。
- 处理：检查消息 → 归一化/重采样 → 写归一化原音 PCM16 → 加载并校验模型 → `embed_repeated` → 写 `watermarked.wav` → 回读音频执行闭环解码 → 计算 SNR/PESQ 与真实波形/频谱。
- 成功 200 结构：

```json
{
  "status": "ok",
  "operation": "encode",
  "model": {
    "key": "official", "display_name": "Official WavMark", "loader_kind": "official",
    "parameters": 2481712, "checkpoint_sha256": "7a3d...3144",
    "checkpoint_step": null, "checkpoint_stage": null, "protocol_version": null,
    "device": "cpu", "dtype": "float32", "segment_samples": 16000,
    "message_bits": 32, "binarize_rule": "decoded >= 0.5"
  },
  "message": {"bits": "11001010110100101101001011010010", "pattern": "1100101011", "payload": "0100101101001011010010", "length_bits": 32},
  "protocol": {
    "name": "wavmark_long_audio_paper10_22",
    "description": "10-bit pattern + 22-bit payload; 1 s EUL; 100 ms guard; SNR repeat control",
    "message_pattern_bits": 10, "message_payload_bits": 22,
    "eul_samples": 16000, "guard_samples": 1600, "chunk_samples": 17600,
    "n_chunks": 7, "encoded_segments": 7, "skipped_segments": 0,
    "tail_samples_unwatermarked": 5120, "tail_seconds_unwatermarked": 0.32,
    "watermarked_eul_samples": 112000, "coverage_ratio": 0.872818,
    "snr_min_db": 20.0, "max_snr_db": 38.0, "repeat_rule": "paper_gt",
    "max_extra_encodes": 10, "single_fragment_no_guard": false,
    "segments": [{"index":0,"start_seconds":0.0,"encoded":true,"skipped":false,"encode_calls":1,"repeats":0,"first_pass_snr_db":30.983,"final_snr_db":30.983,"reason":null}]
  },
  "decode": {"...": "闭环解码结果对象，字段与单独调用 /api/wavmark/decode 的 decoded/decode_status/watermark_detected/metrics/details/warning 结构相同"},
  "metrics": {
    "ber_status": "ok", "bit_errors": 0, "bit_count": 32, "ber_ratio": 0.0, "ber_percent": 0.0,
    "exact_match": true, "exact_rate": 1.0, "best_pattern_similarity": 1.0, "detection_threshold": 0.8,
    "snr_db": 36.8511, "snr_status": "ok", "snr_reason": null,
    "pesq": 4.159, "pesq_status": "ok", "pesq_reason": null
  },
  "warnings": [], "warning": null,
  "audio": {
    "input": {"original_sample_rate":16000,"original_channels":1,"original_duration_seconds":8.02,"normalized_sample_rate":16000,"normalized_channels":1,"normalized_samples":128320,"normalized_duration_seconds":8.02,"reader":"soundfile","mono_mode":"first","resample_method":"none","notices":[]},
    "output": {"sample_rate":16000,"channels":1,"subtype":"PCM_16","samples":128320,"duration_seconds":8.02,"bytes":256684,"clipping_samples":0}
  },
  "timing": {"embed_seconds": 6.0, "roundtrip_decode_seconds": 2.8},
  "visualization": {"original": {"...": "..."}, "watermarked": {"...": "..."}},
  "worker_elapsed_ms": 9540.0, "elapsed_ms": 12240.0,
  "request_id": "32位hex", "artifact_id": "32位hex",
  "files": {"original_wav":"/api/artifacts/.../original.wav","watermarked_wav":"/api/artifacts/.../watermarked.wav","result_json":"/api/artifacts/.../result.json"}
}
```

说明：

- `metrics.ber_* / exact_*` 是闭环解码指标；`snr_*`、`pesq_*` 是嵌入质量指标。`snr_status`/`pesq_status` 可能为 `ok`、`undefined`（如零能量宿主）、`invalid`（过短）、`metric_failed`（异常）；`snr_reason`/`pesq_reason` 说明原因。不可用时值为 `null`，不会伪装为 0。
- `protocol.coverage_ratio = encoded_segments * 16000 / normalized_samples`，实际已嵌入 EUL 占比；guard 与尾部不修改因此不计入覆盖率。`skipped_segments > 0` 时 `warnings[]`/`warning` 给出提示。
- 若全部片段 SNR 低于阈值（静音/极低能量）返回 422 `ENCODE_SKIPPED_LOW_SNR`，不生成文件；其它编码错误由对应 `ENCODE_FAILED` 等返回。
- 若闭环解码状态为 `low_confidence`，仍返回 200 与已生成文件，但 `decode.watermark_detected=false`、整体 `metrics.exact_match=false`、`warnings` 包含原因；调用方应以 `warnings`/`metrics` 为准。
- `decode.details` 包含 `windows_in_grid`、`windows_decoded_total`、`selected_windows`、`selected_positions_samples`、`position_samples`、`offset_samples`、`offset_search_performed`、`offset_search_windows`、`decode_seconds` 等（闭环为同一解码函数）。
- 大小/时长/模型/消息错误码见第 1.2 节。

### `POST /api/wavmark/decode`

- 需登录；`multipart/form-data`：`audio` 文件（必填）、`message` 参考 32-bit 字符串（可选，留空表示不提供参考）、`model`（默认 `official`）。
- 解码算法（实现于 `services/wavmark_worker.py::decode_long_audio`）：
  1. 1.0–1.1 秒输入按单片段 `guard=0` 位置 `[0]` 解码；≥1.1 秒在编码分片网格 `offset + i*17600` 解码，窗口必须完整落在输入内；不足 1 秒在归一化阶段返回 422 `AUDIO_TOO_SHORT`。
  2. 提供参考消息且网格最佳 10-bit pattern 相似度 <1.0 时，对首个 EUL 做 0..<17600、步长 800（5% EUL）的有限偏移搜索，选 `(pattern 相似度, 全 32-bit 与参考一致度)` 最高的偏移重新解码网格；否则不做偏移搜索。
  3. 候选窗口按 `paper_best` 用 `aggregate_candidates(..., method="best")` 聚合：取最高 10-bit pattern 相似度的窗口（并列全部平均后阈值 0.5）得到 32-bit 解码消息；选中窗口数/位置写入 `decode_details`。
  4. 提供参考时：`watermark_detected = best_pattern_similarity >= detection_threshold (0.8)`，`decode_status` 为 `ok` 或 `low_confidence`，并计算 BER/Exact Rate；`low_confidence` 仍返回 best-effort `decoded` 与指标，但调用方不得将其视为可靠恢复。
  5. 不提供参考时：对网格窗口等权聚合（`paper_best` 全 1 相似度），`decode_status="unverified"`、`watermark_detected=null`、BER/Exact Rate 为 `null`，仅作 best-effort 消息输出。
- 成功 200 结构：

```json
{
  "status": "ok",
  "operation": "decode",
  "model": {"...": "同 encode 的 model 元数据，不含路径"},
  "reference_provided": true,
  "reference_message": {"bits": "1100...", "pattern": "...", "payload": "...", "length_bits": 32},
  "decoded": {"message": "11001010110100101101001011010010", "pattern": "1100101011", "payload": "0100101101001011010010", "bits": [1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 0]},
  "decode_status": "ok",
  "watermark_detected": true,
  "metrics": {
    "ber_status": "ok", "bit_errors": 0, "bit_count": 32,
    "ber_ratio": 0.0, "ber_percent": 0.0, "exact_match": true, "exact_rate": 1.0,
    "reference_provided": true, "best_pattern_similarity": 1.0, "detection_threshold": 0.8,
    "snr_db": null, "snr_status": "not_applicable", "snr_reason": "decode_response_has_no_original_host",
    "pesq": null, "pesq_status": "not_applicable", "pesq_reason": "decode_response_has_no_original_host"
  },
  "decode_details": {
    "aggregation": "paper_best", "reference_provided": true,
    "windows_in_grid": 7, "windows_decoded_total": 7,
    "selected_windows": [0,1,2,3,4,5,6],
    "selected_positions_samples": [0,17600,35200,52800,70400,88000,105600],
    "selected_count": 7, "position_samples": 0, "position_seconds": 0.0,
    "offset_samples": 0, "offset_search_performed": false, "offset_search_windows": 0,
    "offset_search_step_samples": 800, "pattern_bits": 10, "payload_bits": 22,
    "single_chunk_no_guard": false, "decode_seconds": 2.916
  },
  "warnings": [], "warning": null,
  "audio": {"input": {"...": "归一化输入元数据"}},
  "visualization": {"input": {"...": "单音频真实波形/频谱"}},
  "worker_elapsed_ms": 3030.0, "elapsed_ms": 5300.0,
  "request_id": "32位hex", "artifact_id": "32位hex",
  "files": {"original_wav": "/api/artifacts/.../original.wav", "result_json": "/api/artifacts/.../result.json"}
}
```

- `decode_status` 语义汇总：

| 值 | `watermark_detected` | 含义 |
|---|---|---|
| `ok` | `true` | 提供了参考，最佳 pattern 相似度 ≥0.8；`decoded` 可视为可靠恢复；BER/Exact Rate 有效 |
| `low_confidence` | `false` | 提供了参考，最佳 pattern 相似度 <0.8；`decoded` 仍给出但明确不可信；`warning` 说明；BER/Exact Rate 仍按参考计算便于诊断 |
| `unverified` | `null` | 未提供参考；`decoded` 为聚合输出但无法校验 pattern，也无法计算 BER/Exact Rate |

- 输入 <1.0 秒：422 `AUDIO_TOO_SHORT`；损坏音频 422 `INVALID_AUDIO`；消息非 32 位 0/1（非空时）422 `INVALID_MESSAGE`；模型未知 422 `INVALID_MODEL`；模型权重加载失败 503 `MODEL_LOAD_FAILED` / `MODEL_UNAVAILABLE`；worker 内部异常 422/500 `DECODE_FAILED` 等。
- **边界说明**：Web 解码仅在编码网格与上述首片段偏移范围搜索，不是离线全窗口 5% BFD；未提供参考消息时不做偏移搜索（没有 pattern 可用于匹配）。这是演示实现的明确边界，页面和文档一致标注。

## 6. 受保护文件与结果接口

### `GET /api/artifacts/{artifact_id}/{filename}`

- 需登录（`require_user`）；`artifact_id` 必须为 32 位小写十六进制；`filename` 仅允许 `original.wav`、`watermarked.wav`、`result.json`，且必须真实存在于该结果目录、不是符号链接。
- HTTP 200；`audio/wav` 或 `application/json`。默认 inline 播放；`?download=1` 时附带 `Content-Disposition: attachment; filename="原文件名"`。
- 缺失、非法 ID、非法文件名、穿越、过期清理后返回 404 `NOT_FOUND`；未登录 401 `AUTH_REQUIRED`。结果默认保留 1 小时。
- 注意：两账号共享同一登录访问域；知道 UUID 且已登录的账号可访问该结果；没有 per-user ACL 或公网签名 URL。

## 7. curl 示例

以下 `<AUDIO>`/`<PUBLIC_KEY>` 替换为本地路径；不要在实际命令历史中写入真实密码。可先交互式读取密码：

```bash
BASE=http://127.0.0.1:8000
read -rsp "admin password: " ADMIN_PASSWORD; echo
curl -sS -c cookies.txt -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"$ADMIN_PASSWORD\"}" \
  "$BASE/api/auth/login"
unset ADMIN_PASSWORD
```

APC 签名/验证：

```bash
# 使用示例音频签名（消息为 UTF-8）
curl -sS -b cookies.txt -F "audio=@deployment/frontend/assets/samples/apc_demo_10s.wav" \
  -F "message=APC 课程演示：内容签名 2026" "$BASE/api/apc/sign" | tee apc_sign.json
# 下载公钥、水印 WAV（artifact URL 从响应 files 字段取）
curl -sS -b cookies.txt "$BASE/api/apc/public-key" -o apc-demo.pk
curl -sS -b cookies.txt "$BASE/api/artifacts/<artifact_id>/watermarked.wav" -o apc_signed.wav
# 用服务器演示公钥验证水印 WAV
curl -sS -b cookies.txt -F "audio=@apc_signed.wav" -F "use_server_key=true" \
  "$BASE/api/apc/verify"
# 上传自定义公钥验证（错误公钥会得到 verified=false 与错误类型）
curl -sS -b cookies.txt -F "audio=@apc_signed.wav" -F "public_key=@apc-demo.pk" \
  -F "use_server_key=false" "$BASE/api/apc/verify"
```

WavMark 嵌入/解码：

```bash
# Official 模型嵌入
curl -sS -b cookies.txt \
  -F "audio=@deployment/frontend/assets/samples/wavmark_demo_8s.wav" \
  -F "message=11001010110100101101001011010010" -F "model=official" \
  "$BASE/api/wavmark/encode" | tee wm_encode.json
curl -sS -b cookies.txt "$BASE/api/artifacts/<artifact_id>/watermarked.wav" -o wm_8s.wav
# 带参考消息解码（计算 BER / Exact Rate 与 pattern 置信度）
curl -sS -b cookies.txt -F "audio=@wm_8s.wav" \
  -F "message=11001010110100101101001011010010" -F "model=official" \
  "$BASE/api/wavmark/decode"
# 不带参考消息（decode_status=unverified，BER/Exact Rate 为空）
curl -sS -b cookies.txt -F "audio=@wm_8s.wav" -F "model=official" \
  "$BASE/api/wavmark/decode"
# WavMark-CV Final step 69350
curl -sS -b cookies.txt \
  -F "audio=@deployment/frontend/assets/samples/wavmark_demo_8s.wav" \
  -F "message=11001010110100101101001011010010" -F "model=wavmark_cv" \
  "$BASE/api/wavmark/encode"
```

案例/状态/退出：

```bash
curl -sS -b cookies.txt "$BASE/api/status"
curl -sS -b cookies.txt "$BASE/api/cases" > cases.json
curl -sS -b cookies.txt "$BASE/api/cases-assets/apc_phase4_paper_vs_repro.png" -o fig.png
curl -sS -b cookies.txt -X POST "$BASE/api/auth/logout"
```

## 8. 日志与隐私契约

- 网关日志（stdout/journald）仅含：启动/关闭、清理计数、每个 API 请求的方法/路径/状态/耗时/请求 ID、登录成功/失败事件（不含用户名？登录失败仅 request_id；成功记录 user/role）、处理操作的结构化摘要（用户、角色、op、request_id、elapsed、status、verified、decode_status、error_type）。**不会**记录 multipart 内容、消息、密码、私钥、公钥文件内容、音频字节或结果文件内容。
- Uvicorn 默认访问日志输出方法/路径/状态；请求参数仅在 URL 查询中（本 API 仅使用 `?download=1`，消息/密钥均不在 URL）。
- 如需更高安全等级（云端），请结合 [cloud_deployment.md](cloud_deployment.md) 的 TLS、受限安全组、Nginx 边缘限流、关闭 docs、系统账户隔离与日志轮转。
