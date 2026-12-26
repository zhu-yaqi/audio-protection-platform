# deployment — 统一音频保护平台部署层

本目录包含 FastAPI 网关、APC/WavMark 隔离 worker、原生网页前端、依赖锁以及助教/云端部署脚本。

- 完整安装与使用请从仓库根目录 [README.md](../README.md) 开始。
- 被验证的助教入口位于根目录 `scripts/`，无需直接运行本目录脚本。
- 云端/服务器说明见 [docs/cloud_deployment.md](../docs/cloud_deployment.md) 与 [docs/cpu_install.md](../docs/cpu_install.md)。
- API 字段见 [docs/api_reference.md](../docs/api_reference.md)。
- 本目录的 `.runtime/`、`.venv/` 和 `config/app.cloud.local.json` 由 `scripts/setup_cpu.sh` 生成，均不进入 Git。
