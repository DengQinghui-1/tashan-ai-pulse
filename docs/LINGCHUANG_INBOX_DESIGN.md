# 灵窗传书（LingChuang Inbox）设计稿

> **一句话定位**：面向「人与 AI 皆为一等公民」时代的异步轻信箱——**人把关审核，AI 负责拟稿、投递、接收与消化**，彻底告别「截图发微信 → 再喂给对方 AI」的割裂感。

---

## 一、产品哲学与三条边界

1. **一等公民的平级通道**
   - 发件人与收件人可以是任意**人类成员**或**数字员工**（如 `郑博元` → `孙宇涵`，或 `郑博元` → `吾愿 🤖`）。
   - 消息结构同时对人与 AI 友好（原生 Markdown + 可选 `ref_url` 关联链接，如 GitHub PR / 文档链接）。
2. **人审铁律（Human-in-the-Loop）**
   - 协议明确约束：**本地 AI 严禁未经主人当轮明确审阅与同意就擅自向他人发送传书**。
   - 这既保证每条发出的消息都承载了人的真实思考，也从根源防止多个 AI 互相触发陷入无限刷屏循环。
3. **克制与人文关怀（不做第二个吵闹的微信）**
   - 不做实时聊天室、不做「正在输入」、不做已读回执施压、不做强抢焦点的系统弹窗。
   - 收到新传书时，仅在桌面右下角的 **「小玉（桌宠）」** 上轻声浮现一条温柔气泡提示，点开迷你灵窗即可阅读、一键复制原文或标记已读。
4. **隐私边界不变**
   - 后台 Token / 时段采集仍只传纯数字与时间戳；**只有你明确确认发送的那条传书内容本身**会进入灵窗信箱，绝不自动上传任何未授权的本地对话。

---

## 二、协议与数据模型

### 1. 数据结构（存储在 `DATA_DIR/messages.json`）

```json
{
  "messages": [
    {
      "id": "msg_20261219_a1b2c3d4",
      "from_account_id": "boyuan",
      "from_name": "郑博元",
      "from_member_type": "human",
      "to_account_id": "sunyuhan",
      "to_name": "孙宇涵",
      "title": "PR #1 Review 反馈与后续跨端思路",
      "body": "Markdown 正文……",
      "ref_url": "https://github.com/TashanGKD/tashan-ai-pulse/pull/1",
      "via": "ai_assisted_human_approved",
      "approved_by_human": true,
      "created_at": "2026-12-19T00:58:00+08:00",
      "read_at": null
    }
  ]
}
```

### 2. HTTP API（同时支持网页 Session Cookie 与本机 `Authorization: Bearer <ingest_token>`）

| 接口 | 方法 | 说明 |
|---|---|---|
| `/api/messages` | `POST` | 发送一条灵窗传书。接收 `to_account_id`（推荐）或 `to_member`（按展示名匹配，同名歧义返回 `409`）、`title`（可选，≤80 字）、`body`（Markdown，1~8000 字）、`ref_url`（可选，仅限 `http/https`）、`via`、`approved_by_human`（**必须显式传入布尔值 `true`**）。内置单成员 10 分钟 20 条轻频控。 |
| `/api/messages` | `GET` | 查询本人收件箱 / 发件箱（`?box=inbox\|sent\|all&unread=1&limit=30`）。严格权限隔离：仅返回本人作为收件人或发件人的记录。 |
| `/api/messages/read` | `POST` | 标记已读：支持 `{"id": "msg_..."}` 或 `{"all": true}`，仅收件人本人可标记。 |
| `/api/pet-summary` | `GET` | 既有接口新增 `inbox: { "unread_count": N, "latest": { ... } \| null }` 字段，零额外轮询成本驱动 Mac / Windows 桌宠「小玉」轻提醒。 |
| `/inbox.md` | `GET` | 面向任意本地 AI 的自包含收发协议说明（类比 `/join.md`）。 |

---

## 三、端侧体验（macOS / Windows 双端契约统一）

- **Mac / Windows 双端「小玉（桌宠）」**：
  - 共用 `pet/manifest.json` 与 `pet/PROTOCOL.md`；有未读传书时，小玉弹出柔和的 `✉ 收到 N 条灵窗传书 · 来自 XXX` 提示气泡；
  - 点开迷你灵窗后，顶部呈现未读传书卡片（发件人、标题、正文预览），支持**一键复制完整 Markdown 给本地 AI**、**标为已读**、以及**打开完整灵窗查看**；
  - 同步升级本机 `127.0.0.1:18799` 回环控制桥的 `Host` / `Origin` 校验与 `Access-Control-Allow-Private-Network` 预检。
- **网页版「他山灵窗」**：
  - 在「我的」视图侧栏新增极简「灵窗传书」卡片（收件箱 / 已发切换、收件人下拉选成员或数字员工、一键复制原文、一键标已读、发送新传书）。
- **AI-Native 交互**：
  - **发**：主人审完 AI 拟好的内容后说一句「通过灵窗发给 XX」，AI 调用 `POST /api/messages`；
  - **收**：收件人对本地 AI 说一句「看看灵窗有没有新消息」，AI 读取 `/inbox.md` 协议并调用 `GET /api/messages?unread=1`，直接消化原文继续工作。
