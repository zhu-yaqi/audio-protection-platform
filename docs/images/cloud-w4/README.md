# 华为云 W4 截图证据归档说明（待接收）

截至 W6.3，本目录**尚未收到真实华为云截图文件**。用户说明真实截图已在另一个支持图像输入的 ChatGPT 对话中提供并查看，但本工作区没有文件，未独立视觉复核或归档。不要创建空白/伪造 PNG，也不要把 W6 本地截图放到这里冒充云端证据；截图作为补充证据，不要求重新部署 ECS。

用户已提供 2026-12-25 华为云 W4 运行结果的文字记录，摘要见：

- `docs/cloud_w4_acceptance_report.md`
- `results/deployment/cloud_w4_acceptance_summary.json`

## 预期文件（如后续决定纳入仓库）

用户实际提供以下文件后，按名称放入本目录；缺失的不要伪造：

1. `01_ecs_console.png`
2. `02_ssh_login.png`
3. `03_platform_home.png`
4. `04_apc_sign.png`
5. `05_apc_verify_valid.png`
6. `06_apc_verify_failed.png`
7. `07_wavmark_official.png`
8. `08_wavmark_cv_failed.png`
9. `09_real_cases.png`
10. `10_system_python.png`
11. `11_health_and_service.png`
12. `12_cpu_torch.png`（以用户实际提供情况为准）
13. `13_service_status.png`（以用户实际提供情况为准）

## 放入前必须检查

- 遮盖公网 IP、内网 IP、实例 ID、云账号标识、历史登录来源 IP、本地密钥路径及其他敏感信息。
- 不显示密码、Token、Session Secret、完整私有配置、SSH 私钥、cookie 或账号文件内容。
- 保留截图中真实指标和成功/失败状态；不得修改实验结果、百分比或错误类型。
- 用户说明截图已在另一支持图像输入的 ChatGPT 对话中查看；本工作区未收到图片，不能宣称本工作区视觉验收完成。若后续归档，需在收到图片后完成视觉复核再标记。
- 截图文件同步后，更新 `results/deployment/cloud_w4_acceptance_summary.json`、`docs/cloud_w4_acceptance_report.md`、`docs/cloud_deployment.md`、`README.md` 与 `RELEASE_MANIFEST.csv`。
