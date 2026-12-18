# 灵窗插件：`tashancli`（他山组织能力插件）

> **定位**：以「他山灵窗」为统一桌面入口，将 [TashanGKD/tashancli](https://github.com/TashanGKD/tashancli) 作为一个可插拔插件按需挂载。不开启时，灵窗依然是 100% 独立零依赖的私人伴侣。

## 槽位与能力
- **`web_card`**：在灵窗「我的 → 灵窗小程序」中展示 `tashancli` 快捷卡片，支持一键复制常用命令（统一登录、身份核验、技能搜索、秘书代办）并直达仓库文档。
- **`cli_bridge`**：配合本地智能体使用 `tashan` CLI 检索组织 Skill、调用经授权的腾讯会议 / 飞书等云端能力。
- **`pet_bubble`（预留）**：后续对接 `tashancli` 只读待审批计数接口后，桌角「小玉」可在有待审批组织代办时轻声冒泡提醒。

## 安全边界
- 所有组织密钥与云端凭据均保留在 `tashancli` 云端与本机系统钥匙串中，**灵窗绝不保存任何组织密钥明文**。
- 详见 [docs/TASHANCLI_INTEGRATION_PLAN.md](../../docs/TASHANCLI_INTEGRATION_PLAN.md)。
