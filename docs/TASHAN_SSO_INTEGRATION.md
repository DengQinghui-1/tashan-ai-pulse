# 他山之石（小玉）统一登录

小玉使用 [他山统一认证](https://login.tashan.ac.cn/) 的 PKCE S256 协议。网站启用 SSO 后，新用户通过他山账号登录或注册。小玉保存身份映射、业务数据和本站会话，不为新用户设置独立密码。已有设备的采集凭据继续用于设备接口。

## 在子路径部署

以 `https://preview.tashan.ac.cn/quota/` 为例。

1. 在[网站登录接入](https://login.tashan.ac.cn/admin/sso)里查重，未登记时填写网站名称「他山之石」和 `https://preview.tashan.ac.cn`。登记地址只含 HTTPS 域名，管理后台生成的回调固定为 `https://preview.tashan.ac.cn/auth/callback`。同一域名只能登记一次，若已有其他应用使用该回调，先协调独立域名。
2. 下载配置，保留生成的站点凭据。确认下表字段，特别是 `basePath` 和 `redirectUri`，必须同时指定。配置只能交给网站后端，不能放进静态目录、日志、工单或 Git。

   | 字段 | 本例的值 |
   | --- | --- |
   | `origin` | `https://preview.tashan.ac.cn` |
   | `loginUrl` | `https://login.tashan.ac.cn/login` |
   | `apiBase` | `https://login.tashan.ac.cn/api` |
   | `basePath` | `/quota` |
   | `redirectUri` | `https://preview.tashan.ac.cn/auth/callback` |

3. 网关保留 `/quota/` 去掉前缀后转发的规则。增加根路径的精确匹配，转发至同一个小玉后端，保留查询参数。不要记录回调查询串。以下示例假设已有名为 `quota_backend` 的 upstream。检查 Nginx 配置后平滑重载。

   ```nginx
   location = /auth/callback {
       access_log off;
       proxy_pass http://quota_backend/auth/callback;
       proxy_http_version 1.1;
       proxy_set_header Host $host;
       proxy_set_header X-Real-IP $remote_addr;
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_set_header X-Forwarded-Proto https;
   }
   ```

4. 将配置以服务用户所有、权限 `0600` 原子安装到数据目录的 `tashan_sso_site.json`，再以该用户执行 `systemctl --user restart tashan-quota-monitor.service`。若设置了 `TASHAN_SSO_CONFIG`，它优先于数据目录和 `.local/site.json`。配置文件存在但无法解析时修复配置，系统不会重新开放本地密码登录。未指定配置且无配置文件的自部署实例继续使用本地账号。

## 旧账号与业务数据

先用他山账号登录。老成员应在接入新设备前，通过工作台认领原账号。仅在认领时向本站提交一次旧账号和密码。认领会切换到原业务账号，不自动合并两个账号的历史数据。

| 原字段及语义 | 统一字段、类型与来源 | 可见范围及冲突处理 |
| --- | --- | --- |
| `username` 本地登录名、`account_id` 业务主键 | 认证返回正整数 `user_id`，本站构造字符串 `sub = topiclab:<user_id>` | 本人和后端使用映射。保留旧主键，禁止按姓名、同名登录名或手机号合并，已绑定的旧账号不能重复认领 |
| `display_name` 小玉成员显示名 | 初次登录用统一资料 `profile.display_name` 或 `username` 字符串 | 按原成员展示范围使用，保留历史别名，不用显示名判断身份或权限 |
| `role` 站内角色 | 本站字符串，新增用户默认 `viewer` | 仅本站授权使用，认领后沿用原角色，不从统一资料推断管理员 |
| 玉号、设备、用量、好友与传书 | 保留本站业务键和原记录 | 沿用原业务可见范围，通过映射读取，不写入统一资料 |
| 旧密码盐与摘要 | 无对应统一字段 | 只在本站核验旧账号归属，不上传到统一认证 |

切换前备份原数据和原配置。需回退时恢复上次可用的服务版本和对应配置，保留旧数据和新映射，避免覆盖切换后产生的记录。

## 上线检查

- 未登录访问 `/quota/api/me` 应返回 401 和 `sso_enabled: true`。此标记只说明选择了 SSO 模式。检查登录弹窗只显示统一入口，本地注册、登录、改密和匿名创号接口返回 403。
- 打开 `/quota/auth/login`，确认跳向统一登录页、回调为根路径、挑战方式为 S256。无状态访问 `/auth/callback` 应返回 400。正常登录后应回到 `/quota/#workspace`。
- 使用测试账号检查 `/quota/api/me` 已登录、60 秒后会话复核、退出撤销及重登玉号一致。只用专门的旧测试账号验证认领和历史记录。不要在验收记录中附带完整跳转地址、Cookie 或令牌。
