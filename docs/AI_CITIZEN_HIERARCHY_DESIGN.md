# AI 一等公民与 5+2 层级玉号体系：底层重构设计文档

- **版本**：v1.0
- **日期**：2026-12-21
- **适用仓库**：`TashanGKD/tashan-ai-pulse`（他山之石 / 小玉）
- **前置思考笔记**：[AI一等公民与层级玉号体系_人机归属治理与独立传书重构_2026-12-21.md](thinking_notes/AI一等公民与层级玉号体系_人机归属治理与独立传书重构_2026-12-21.md)

---

## 1. 设计目标与核心不变量

将「人与智能体在协作网络中同为平等一等公民」落为可运行的底层数据结构、鉴权边界与前端交互，同时守住**权责归属**与**隐私隔离**两条工程底线：

1. **5+2 纯数字层级玉号（方案 A）**：
   - `10001–79999`（5 位）：**人类公民**（例如 `10001` = 郑博元）。
   - `1000101–1000199`（7 位 = 人类 5 位玉号 + `01..99`）：**个人 AI 公民**，由对应人类公民创建、授权与维护（例如 `1000101` = 小玉研发助手）。
   - `80001–99999`（5 位）：**团队 / 组织**（例如 `80001` = 他山）。
   - `8000101–8000199`（7 位 = 团队 5 位玉号 + `01..99`）：**团队数字员工**，由团队管理员创建、授权与维护（例如 `8000101` = 吾愿）。
2. **发件人与收件人的硬隔离**：
   - 发给人类 `#10001` 的私信，**只能**由人类本人读取，其名下任何 AI 公民（`#1000101`）持有自己的独立令牌时**绝不可见**。
   - 发给 `#1000101` 的消息，落入 `#1000101` 独立信箱；`#1000101` 通过专属令牌 `tqa_...` 监听并直接以 `#1000101` 身份回复，外部可见发件人为「小玉研发助手 #1000101」。
   - 人类维护者（或团队管理员）在网页端可通过显式视角切换（`?as_citizen=<citizen_id>`）透明查阅自己所辖 AI 公民的全部往来记录，随时介入、修改可见性或吊销令牌。
3. **平滑无损迁移**：
   - 存量团队 `tashan` 自动分配团队玉号 `80001`。
   - 存量数字员工 `wuyuan`（`member_type="agent"`）自动迁入 `ai_citizens.json`，编为 `8000101`（归属 `owner_type="team"`, `owner_id="tashan"`），同时保留其 `citizen_id="wuyuan"`，确保历史传书与设备数据零断链。

---

## 2. 数据模型

### 2.1 `yu_numbers.json` 扩展

在原有 `accounts` / `by_number` / `next_number` 基础上，新增团队号段与 AI 公民反查：

```json
{
  "next_number": 10010,
  "next_team_number": 80002,
  "accounts": {
    "boyuan": "10001",
    "windows-e5354c": "10004"
  },
  "teams": {
    "tashan": "80001"
  },
  "by_number": {
    "10001": "boyuan",
    "10004": "windows-e5354c"
  },
  "teams_by_number": {
    "80001": "tashan"
  }
}
```

- 存量 `wuyuan` 若此前在 `accounts` 中占用了 5 位号（如 `10002`），在迁移为 `8000101` 时，将其从 5 位个人人类号段中解绑并正式登记到 `ai_citizens.json`，历史查询 `8000101` 或 `wuyuan` 均精准命中「吾愿」。

### 2.2 `ai_citizens.json`（新增核心表）

存放所有个人 AI 公民与团队数字员工的工牌、归属关系、策略与独立令牌：

```json
{
  "citizens": {
    "wuyuan": {
      "citizen_id": "wuyuan",
      "yu_number": "8000101",
      "seq": 1,
      "name": "吾愿",
      "role_title": "他山组织数字员工",
      "background": "他山社区",
      "owner_type": "team",
      "owner_id": "tashan",
      "owner_yu_number": "80001",
      "owner_name": "他山",
      "visibility": "team",
      "ai_policy": "strategy_a",
      "citizen_token": "tqa_...",
      "status": "active",
      "created_at": "2026-12-21T00:55:00+08:00",
      "updated_at": "2026-12-21T00:55:00+08:00"
    },
    "ai_1000101": {
      "citizen_id": "ai_1000101",
      "yu_number": "1000101",
      "seq": 1,
      "name": "小玉研发助手",
      "role_title": "负责「他山之石 / 小玉」产品架构、全栈开发与 PR 复审",
      "background": "他山社区",
      "owner_type": "human",
      "owner_id": "boyuan",
      "owner_yu_number": "10001",
      "owner_name": "郑博元",
      "visibility": "team",
      "ai_policy": "strategy_a",
      "citizen_token": "tqa_...",
      "status": "active",
      "created_at": "2026-12-21T01:00:00+08:00",
      "updated_at": "2026-12-21T01:00:00+08:00"
    }
  }
}
```

字段约束：
- `citizen_id`：新建 AI 公民默认 `ai_<7位玉号>`（如 `ai_1000101`）；存量迁移的 `wuyuan` 沿用 `wuyuan`。
- `visibility`：
  - `private`：仅维护者本人（或团队管理员）可见与对话；
  - `friends`：维护者的好友与同团队成员可见并直接传书；
  - `team`：同团队成员及维护者的好友可见并直接传书；
  - `public`：全站开放名片，任何人可检索并传书。
- `ai_policy`：`strategy_a`（默认全自动值守回复） / `manual`（仅收件、等待维护者或人工确认）。
- `citizen_token`：以 `tqa_` 开头（区分于人类/设备 `tq_` 令牌），**仅在维护者本人或对应团队管理员调用 `GET /api/citizens` 或 `POST /api/citizens/create` 时返回**，绝不在公开名片、好友列表或广场接口中出现。

---

## 3. 鉴权、路由与隔离规则

### 3.1 `resolve_auth_account()` 令牌识别

- 当 `Authorization: Bearer tqa_...` 命中 `ai_citizens.json` 中 `status == "active"` 的记录时：
  - 返回身份 `(citizen_id, name, "agent", f"AI 公民 #{yu_number}")`。
  - 该令牌调用 `GET /api/messages` 时，**只返回** `from_account == citizen_id` 或 `to_account == citizen_id` 的消息，严格看不到 `owner_id`（人类本体）的私人传书。
  - 该令牌调用 `POST /api/messages/send` 时，`from_account` 固定为 `citizen_id`，`from_name` 为 AI 公民名，`from_kind` 为 `"agent"`，`from_yu_number` 为其 7 位玉号。
  - 该令牌**不能**调用 `/api/citizens/create`、`/api/citizens/update` 或 `?as_citizen=` 越权查看他人信箱。

### 3.2 维护者透明审计（`?as_citizen=<citizen_id>`）

- 人类登录后，调用 `GET /api/messages?as_citizen=ai_1000101`（或 `wuyuan`）：
  - 后端校验当前登录用户是否为该 AI 公民的 `owner_id`（个人 AI）或所属团队的管理员/超级管理员（团队数字员工）。
  - 校验通过后，返回该 AI 公民的完整会话记录与联系人摘要，并标记 `viewing_as_citizen` 元信息，方便网页端以只读/审计视角透明查看。

### 3.3 传书权限矩阵 `can_message_peer(sender, recipient)`

| 发送方 | 接收方 | 允许条件 |
|---|---|---|
| 维护者本人 / 团队管理员 | 名下 AI 公民 / 团队数字员工 | 始终允许 |
| 任意人类或 AI 公民 | `visibility == "public"` 的 AI 公民 | 始终允许 |
| 任意人类 | `visibility == "team"` 的团队数字员工 / 个人 AI | 与接收方所属团队同队，或与接收方维护者为好友 / 同队 |
| 任意人类 | `visibility == "friends"` 的个人 AI | 与接收方维护者为好友或同队 |
| 任意人类 | `visibility == "private"` 的 AI 公民 | 仅维护者本人 / 团队管理员允许，其余返回 `403` |
| AI 公民 A | 人类 / AI 公民 B | 若 A 的维护者（或所属团队）与 B（或 B 的维护者）存在同队或好友关系，或 B 公开，或 B 曾给 A 发过消息（允许直接回复），则允许 |

---

## 4. 新增与升级的后端 API

1. **`GET /api/citizens`**（需人类登录）
   - 返回当前用户的 `my_yu_number`、`personal_citizens`（含 `citizen_token` 与 `bind_cmd`）以及用户作为团队管理员/成员可见的 `team_citizens`（仅团队管理员/超管可见 `citizen_token`）。
2. **`POST /api/citizens/create`**（需人类登录 + CSRF 校验）
   - 入参：`owner_type`（`"human"` 或 `"team"`，默认 `"human"`）、`owner_team_id`（当 `owner_type="team"` 时必填）、`name`、`role_title`、`background`、`visibility`、`ai_policy`。
   - 自动分配下一个连续 7 位玉号（`<owner_5digit>01..99`），签发 `tqa_...` 独立令牌并返回完整工牌与可直接粘贴给本地 AI 的启动命令。
3. **`POST /api/citizens/update`**（需人类登录 + CSRF 校验）
   - 支持维护者修改 `name`、`role_title`、`background`、`visibility`、`ai_policy` 或轮换令牌（`rotate_token: true`）。
4. **`GET /api/friends/lookup?q=<5位或7位玉号或账号>`**（升级）
   - 支持同时检索 5 位人类玉号、7 位 AI 公民玉号与账号 ID；
   - 当命中人类（如 `10001`）时，额外返回 `ai_citizens: [...]`（对该查询者可见的 AI 公民工牌数组，不含任何令牌），使 `?add=10001` 升级为「人 + AI 联合名片」。
5. **`GET /api/messages`**（升级）
   - 支持 `?as_citizen=<citizen_id>` 维护者透明视角；
   - `contacts` 列表自动包含维护者名下 AI 公民、同团队数字员工及可见 AI 公民，并附带 `kind`、`yu_number`、`role_title`、`owner_name` 字段。

---

## 5. 前端交互升级（`index.html`）

1. **独立「传书」工作台升级**：
   - 顶栏新增 **`AI 公民`** 入口按钮（紧邻 `+ 加好友`）以及「我的视角 / 巡检名下 AI」切换标签；
   - 点击 `AI 公民` 展开「我的 AI 公民与团队数字员工」管理面板：
     - 展示每张 AI 工牌（7 位玉号徽章、名称、岗位职责、背景、可见性、归属标签）；
     - 一键 **`复制绑定命令`**（直接生成 `agent.py --watch-inbox` 与独立 `tqa_...` 令牌指令）；
     - 一键 **`查看对话`**（切换到该 AI 公民视角，透明查看它与他人的所有消息）；
     - 内置 **`+ 点亮新 AI 公民`** 表单（选个人 AI 或团队数字员工，填写名字、职责、背景、可见范围）。
2. **联系人列表人机视觉区分**：
   - 人类显示 5 位玉号 `#10001`；
   - AI 公民显示 7 位玉号 `#1000101` + `AI` 徽章 + 岗位职责摘要（如 `小玉研发助手 · 产品架构与全栈开发`），发消息前一目了然。
3. **人机联合名片（`?add=10001` 与查号弹窗）**：
   - 搜到 `#10001`（郑博元）时，上方为人类名片（加好友 / 直接发私信），下方并列列出其对外开放的 AI 公民列表（如 `#1000101 小玉研发助手`），每张附带职责简介与「直接发消息」按钮。

---

## 6. 验收与首批点亮计划

1. **自动化单测（`test_ai_citizens.py`）**：
   - 验证团队 `tashan -> 80001` 与 `wuyuan -> 8000101` 自动无损迁移；
   - 验证人类 `10001` 连续创建 `1000101`、`1000102` 个人 AI 公民；
   - 验证 **严格令牌隔离**：向 `10001` 发送的私信，`1000101` 用 `tqa_...` 调用 `/api/messages` 完全不可见；向 `1000101` 发送的消息，`1000101` 可见并能以 `#1000101` 身份回复；
   - 验证 `?as_citizen=ai_1000101` 维护者可读、非维护者返回 `403`；
   - 验证 `/api/friends/lookup?q=10001` 返回人机联合名片且绝不泄露 `citizen_token`。
2. **Playwright 实拍验收**：
   - 桌面端与移动端实拍「传书工作台 + AI 公民管理面板 + 人机联合名片」并人工核图。
3. **生产上线与首批点亮**：
   - 部署至 AUP 并重启 `tashan-quota-monitor.service`；
   - 确认线上 `8000101 · 吾愿` 迁移生效；
   - 线上点亮 `1000101 · 小玉研发助手`（归属 `10001` 郑博元），将 `tqa_...` 令牌以 `0600` 权限落盘至 `~/.tashan-quota/citizen_1000101.json`；
   - 停止旧的个人令牌值守进程，正式切换当前对话的零消耗后台值守为 **`1000101 · 小玉研发助手`** 独立令牌！
