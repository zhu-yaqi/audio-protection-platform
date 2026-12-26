# admin / teacher 与产物访问核对

本轮对发布版代码做只读核对，未新增权限功能。`admin` / `teacher` 是初始化账号与显示标签，当前没有不同的功能权限；不能描述为完整 RBAC、多租户或用户间数据隔离。

| 功能 | admin | teacher | 未登录 |
|---|---|---|---|
| 首页、APC、WavMark、案例 UI | 可使用 | 可使用 | 仅登录页/公开外壳 |
| 状态、模型、公钥、案例 API | 可使用 | 可使用 | 401 |
| APC 签名/验证、Official/CV 编解码 | 可使用 | 可使用 | 401（上传解析前鉴权） |
| 受保护案例图/示例音频/产物 URL | 登录态有效即可 | 登录态有效即可 | 401 |
| 注册、账号管理、管理员专属 API | 未实现 | 未实现 | 未实现 |
| health、login、logout | 可调用 | 可调用 | 公开路由；logout 仅清除调用方 cookie |

- `deployment/api/app.py:124` 的 `require_user` 核对 Cookie 签名、账号存在和 role 一致性；`api_access` 增加按 username 限流，不区分 admin-only 操作。
- 四个处理接口复用同一鉴权依赖；前端按有无登录态显示页面，role 仅用于标签；模型禁用取决于权重可用性。
- `deployment/api/app.py:716` 下载只要求 `require_user`；`artifacts.py:105` 按 artifact ID / 文件白名单找文件，没有 creator/owner 检查。因此知道有效 URL 的 teacher 可以访问 admin 产物，反向也一样。随机 ID 是降低猜测概率，不是 ACL。
- 产物 TTL 依赖周期清理（配置通常为 1 小时 / 5 分钟清理）；下载时不按文件年龄做独立到期判定。不能承诺满 1 小时即不可访问。
- `deployment/api/app.py:381` 的 logout 删除浏览器 Cookie；HMAC Session 为无状态，不在服务端撤销已复制 token。修改密码不会立即撤销该 token；若需撤销需安全轮换 session secret 并使服务重新加载配置。
- 发布配置关闭 API docs；若另行启用 `/api/docs` / OpenAPI，它们本身没有登录依赖，不应说“所有 API 均需登录”。首页外壳、登录资源与 health 是公开的。
- 本轮 GUI/API 的实际执行结果另见 `browser_acceptance_summary.json`；此文档中未实测的权限范围依据代码核对，不把代码事实当成所有端点动态测试已完成。

本轮独立 HTTP 实测（`results/deployment/permissions_http_check.json`）：admin 创建的同一 WAV 对 admin/teacher 都返回 200 且 SHA256 相同，匿名和两账号正常登出后请求均为 401。这确认是登录态共享产物，不是按用户隔离；测试没有验证复制 Cookie 被服务端撤销。
