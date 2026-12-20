# 他山统一认证（`TashanGKD/tashan-auth`）接入指南

「他山之石（小玉）」后端（`server.py`）已原生实现官方 `TashanGKD/tashan-auth`（`https://login.tashan.ac.cn`）PKCE SSO 接入协议：
- **零外部依赖**：纯 Python 标准库实现 `/auth/login`（PKCE `S256`）、`/auth/callback`（换票与 `sub` 映射）、`60s` 上游会话复核（`POST /auth/sso/session/check`）与退出撤销（`POST /auth/sso/session/revoke`）。
- **严格字段映射**：以稳定身份 `sub`（`topiclab:<user_id>`）映射本地业务数据（玉号、设备、Token 统计、时空世界线、好友与传书），**绝不按姓名或手机号自动合并账号**。
- **老账号无损认领**：老成员通过他山统一账号首次登录后，可通过 `POST /api/my/claim-legacy` 核验一次原本地账密，无损继承原有玉号（如 `10001`）与全部历史记录。
- **开源自部署兼容**：未配置站点凭据时自动回退本地账密模式（注册强制校验确认密码）。

## 一键启用步骤（收到配置文件后）

1. 管理员访问 `https://login.tashan.ac.cn/admin/sso`，登记网站：
   - 网站名称：`他山之石`
   - HTTPS 首页地址：`https://preview.tashan.ac.cn/quota/`（回调地址：`/quota/auth/callback`）
2. 点击 **生成接入配置 → 下载配置文件**（不要提交进 Git 仓库，`.local/` 已在 `.gitignore` 中忽略）。
3. 将配置文件放到 AUP 生产数据目录并设为 `0600` 权限，如站点部署在 `/quota` 子路径下，可在 JSON 中补充 `"basePath": "/quota"` 与 `"redirectUri": "https://preview.tashan.ac.cn/quota/auth/callback"`：
   ```bash
   chmod 600 /home/aup/tashan-quota-data/tashan_sso_site.json
   systemctl --user restart tashan-quota-monitor.service
   ```
4. 刷新 `https://preview.tashan.ac.cn/quota/`，登录弹窗会自动呈现 **「使用他山统一账号登录 / 注册」** 按钮。
