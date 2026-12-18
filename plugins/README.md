# 他山灵窗 · 插件 / 小程序开发规范（v1）

> **一句话架构哲学**：**他山灵窗内核永远保持极简、零依赖、克制**（只管统一主体身份、小玉桌宠、24h 人/AI 节律与灵窗传书）；所有好玩、有用的扩展能力（`tashancli` 组织能力、古典专注曲库、个人/AI 画像、微信/Agent 雷达、电子文创小游戏）一律以 **「插件 / 小程序」** 形式按需挂载，**用户自主开关、并行共创互不踩脚、用完可日抛**。

---

## 一、4 个标准槽位（Standard Slots）

每个插件通过声明自己使用的槽位，与灵窗宿主解耦对接：

| 槽位 ID | 名称 | 能力说明 | 适用场景 |
|---|---|---|---|
| `web_card` | **灵窗网页卡片** | 在网页版「我的 → 灵窗小程序」中渲染一张独立小卡片（用户开启后显示，关闭即彻底消失） | 古典专注曲库播放器、`tashancli` 快捷面板、个人画像卡 |
| `pet_bubble` | **小玉轻气泡** | 经由 `/api/pet-summary` 推送克制的只读短文案，触发桌角「小玉」轻声冒泡（受静默免打扰控制） | 深夜休息提醒、`tashancli` 待审批代办提醒、音乐切歌提示 |
| `cli_bridge` | **本地命令 / 外部工具桥** | 声明与本机 CLI 或外部仓库的轻量协作命令（供用户一键复制或供本地 AI 调用，绝不向服务端上传密钥） | `tashancli`、数字员工微信桥、本地 Agent 雷达 |
| `permissions` | **最小权限声明** | 显式声明插件需要的权限（如 `audio_playback`、`readonly_cli`、`none`），严禁隐式访问内核凭据或未授权本地日志 | 全部插件必填，供用户与 AI 审阅 |

---

## 二、极简清单协议（`plugins/<plugin-id>/plugin.json`）

每个插件放在 `plugins/<plugin-id>/` 目录下，核心只需要一个 `plugin.json`（灵窗服务端自动扫描发现，无需修改内核注册表）：

```json
{
  "schema": 1,
  "id": "classical-radio",
  "name": "古典专注曲库",
  "version": "0.1.0",
  "author": "郑博元 & 孙宇涵",
  "icon": "🎻",
  "description": "按科研/写代码/放空场景随机播放 3–5 分钟古典室内乐，安静陪伴探索节律。",
  "slots": ["web_card", "pet_bubble"],
  "permissions": ["audio_playback"],
  "default_enabled": false,
  "renderer": "classical-radio",
  "repo": "https://github.com/TashanGKD/tashan-ai-pulse",
  "readme": "plugins/classical-radio/README.md"
}
```

### 字段说明
- `id`：全仓库唯一短名（仅限小写字母、数字、连字符 `a-z0-9-`），须与目录名一致；
- `slots`：数组，取自 `["web_card", "pet_bubble", "cli_bridge"]`；
- `permissions`：显式权限声明（如 `["none"]`、`["audio_playback"]`、`["readonly_cli"]`）；
- `default_enabled`：推荐默认为 `false`（克制原则：由每位成员按需开启，不强塞给所有人）；
- `renderer`：前端内建轻量渲染器标识（或自定义静态说明文档 `readme`）。

---

## 三、首批示范插件

| 插件目录 | 定位 | 使用槽位 | 状态 |
|---|---|---|---|
| [plugins/tashancli](tashancli/README.md) | 把 `TashanGKD/tashancli` 作为灵窗插件挂载（统一登录态、技能目录、组织待审批快捷入口） | `web_card`, `pet_bubble`, `cli_bridge` | 示范 v0.1 |
| [plugins/classical-radio](classical-radio/README.md) | 灵窗古典专注随机曲库（支持多场景筛选与故事乐评，欢迎持续往 `tracks.json` 添曲） | `web_card`, `pet_bubble` | 示范 v0.1 |

---

## 四、AI-Native 一句话共创插件

不需要懂整套前后端——把本文件链接和你的想法丢给你的本地 AI 即可：

> 请阅读 `plugins/README.md`，帮我在 `plugins/<我的插件名>/` 下创建一个符合 v1 规范的灵窗小程序（包含 `plugin.json` 与 `README.md`），不改动灵窗内核核心逻辑，做完帮我提 PR。

### 安全红线
1. 服务端**绝不自动执行**插件目录里的任意脚本；静态资源托管仅开放安全扩展名并严格防路径穿越；
2. 插件不得读取或外传内核 `users.json`、`registry.json` 令牌或成员对话原文；
3. 任何涉及外部发消息或组织写操作的插件，必须显式走确认/审批边界。
