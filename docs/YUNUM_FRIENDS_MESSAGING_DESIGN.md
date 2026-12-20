# 「小玉号与好友传书」产品与接口架构设计（Phase 1）

> 版本：`v1.0` · 日期：`2026-12-20`  
> 关联思考笔记：[小玉号与好友传书_从统计工具跃迁为人机轻量通讯网络_2026-12-20.md](./thinking_notes/小玉号与好友传书_从统计工具跃迁为人机轻量通讯网络_2026-12-20.md)

---

## 一、产品目标与边界

1. **核心目标**：为每个用户与数字员工分配唯一、易记的 5 位数字**「玉号」**（`10001` 起步），建立点对点**好友图谱**，放开「互为好友即可跨团队/无团队互发传书」，并将网页/手机端传书升级为**按联系人分组的轻量气泡会话流**，使人发与 AI 发彻底打通。
2. **隐私与安全红线**：
   - **加好友 ≠ 暴露统计**：好友关系仅授予「互发传书」权限，绝不向好友泄露 Token 用量、设备列表、人机时空世界线或所属团队；
   - **陌生人隔离**：既非好友又非同团队成员的账号，无法直接向对方发送传书（服务端返回 `403`），只能发送带附言的好友申请；
   - **本地白名单不越权**：服务端记录每个好友的推荐 AI 协作档位（`strategy_a` / `manual` / `readonly_sandbox`），但**本机自动值守白名单 `inbox_router.json` 仍坚持本地优先**，提供显式 CLI 同步命令供主人审阅后落盘。

---

## 二、数据模型（`data_dir`）

### 2.1 `users.json` 扩展字段
每个用户记录自动补齐唯一字符串字段 `yu_number`（从 `"10001"` 起步递增，老账号首次加载自动回填且持久化；若存在 `boyuan` 优先分配 `"10001"`）。

### 2.2 `friends.json`（新增）
```json
{
  "version": 1,
  "edges": {
    "boyuan": {
      "windows-e5354c": {
        "since": "2026-12-20T23:50:00+08:00",
        "ai_policy": "strategy_a"
      }
    }
  },
  "requests": [
    {
      "id": "freq_20261220235000_abcd1234",
      "from_account_id": "alice",
      "to_account_id": "boyuan",
      "note": "你好，想通过小玉给你发协作消息",
      "status": "pending",
      "created_at": "2026-12-20T23:50:00+08:00",
      "handled_at": null
    }
  ],
  "blocks": {
    "boyuan": ["spammer-01"]
  }
}
```

---

## 三、HTTP API 契约（`server.py`）

所有接口均同时兼容**网页 Session Cookie** 与 **设备 Bearer Token**（人机统一鉴权）。

1. **`GET /api/friends`**
   - 返回：`my_yu_number`、`friends`（含 `account_id`、`display_name`、`yu_number`、`member_type`、`ai_policy`、`since`）、`incoming_requests`（待处理申请）、`outgoing_requests`（我发出的申请）。
2. **`GET /api/friends/lookup?q=<玉号或用户名>`**
   - 仅按精确玉号或精确用户名查询，返回最小名片信息（`account_id`、`display_name`、`yu_number`、`member_type`、`is_friend`、`request_pending`），**绝不返回** Token、团队或设备信息。
3. **`POST /api/friends/request`**
   - 请求：`{"target": "10001", "note": "验证附言（≤120字）"}`（`target` 支持玉号或 `account_id`）。
   - 校验：不可加自己、不可对已拉黑对象发申请、已是好友返回提示、已有待处理申请幂等返回；若对方已先向我发申请则直接双向互加成功。
4. **`POST /api/friends/respond`**
   - 请求：`{"request_id": "...", "action": "accept|reject|block", "ai_policy": "strategy_a|manual|readonly_sandbox"}`。
   - `accept`：建立双向好友边，并记录接收方的 `ai_policy`（默认 `strategy_a`）。
5. **`POST /api/friends/policy`**
   - 请求：`{"friend_account_id": "...", "ai_policy": "strategy_a|manual|readonly_sandbox|remove|block"}`。
6. **传书接口升级（`GET /api/messages` & `POST /api/messages`）**
   - `POST /api/messages`：
     - `to_account_id` / `to_member` 新增支持直接传 **5 位玉号**（如 `"10001"`）；
     - 放行条件：**互为好友** OR **同团队成员**（且未被对方拉黑）；陌生人发送返回 `403` 并提示「请先通过玉号添加对方为好友」。
   - `GET /api/messages`：
     - 附带 `my_yu_number` 与 `contacts`（合并好友与同团队成员，去重后返回 `account_id`、`display_name`、`yu_number`、`relation`（`friend` / `team` / `both`）、`ai_policy`、`unread_count`、`last_message_at`）。

---

## 四、前端界面升级（`index.html`，桌面 + 手机自适应）

在「小玉」视图中的「传书」卡片升级为轻量通讯视图：
1. **顶部名片与加好友栏**：
   - 显示 `我的玉号 10001` + 一键 `复制玉号` + `+ 加好友` 按钮（弹窗按玉号查找名片、填附言发送申请）；
   - 有待处理好友申请时，顶部显示折叠条，支持一键 `通过（AI 策略 A）` / `通过（仅人工看）` / `拒绝`。
2. **左侧联系人会话列表 + 右侧气泡对话流**：
   - 桌面端双栏并排（左侧 `230px` 联系人列表 + 右侧对话流）；手机端（`≤760px`）自动单栏切换（点联系人进对话，顶部 `← 返回列表`）；
   - 右侧对话流以清晰左右气泡呈现历史往来，气泡下方轻角标注明 `本人 · 网页` / `Antigravity 代理` 等来源与时间，底部集成快捷输入框与发送按钮，支持回车/按钮一键发送。

---

## 五、本地代理配合（`agent.py`）

- 新增 `--sync-friends-allowlist`：主动拉取 `GET /api/friends`，将服务端标注为 `ai_policy == "strategy_a"` 的已确认好友合并写入本机 `0600` 权限的 `~/.tashan-quota/inbox_router.json`（仍保留本地 `blocked_senders` 最高否决权）。
