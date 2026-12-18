# 「他山灵窗」× `tashancli` 联动规划（方案 A + B）

> **核心原则（架构为产品定位服务）**
> `tashancli` 是他山组织的「企业级权限治理与云端执行底座」，而「他山灵窗」是「我与我的智能体们的个人共生小窗」。两者**平级互通、绝不寄生**：
> - 灵窗开源核心永远保持 **Python 零依赖、1 分钟独立自建、断开即私人伴侣**；
> - 与 `tashancli` 的全部联动均以**可选薄桥**形式存在，不装 `tashancli` 时灵窗 100% 独立运转。

---

## 一、方案 A（已就绪 · 零侵入）：上架 `tashancli` 技能目录

- **交付物**：[skills/tashan-lingchuang/SKILL.md](../skills/tashan-lingchuang/SKILL.md)
- **接入方式**：直接推送到 `tashan-skills` 仓库并通过 `tashancli` 目录分发（目标稳定名：`public/tashan-lingchuang`）。
- **价值**：
  - 他山成员安装 `tashancli` 后，直接对 Codex / Claude Code 说「用 `tashan` 搜索他山灵窗」，即可拉取经组织签名的最新版本，自动完成接入、升级 `agent.py`、启动小玉或收发灵窗传书；
  - 彻底替代人工在微信群里反复转发 `/join.md` 与 `/changelog.md` 链接。

---

## 二、方案 B（中期联动 · 两条可选薄桥）

### B1. 免邀请码的统一身份桥（`POST /api/join-tashan`，可选启用）

- **现状痛点**：他山内部成员目前还需向管理员索取邀请码，并维护一套独立于 TopicLab 的灵窗账号密码。
- **薄桥设计**：
  1. 成员在本机已通过 `tashan login` 完成 TopicLab 统一登录；
  2. 灵窗服务端可选配置环境变量 `TASHAN_AUTH_VERIFY_URL`（指向 `tashancli` / TopicLab 的 `whoami` 验签端点）；
  3. 新增可选接口 `POST /api/join-tashan`：验证上游短期令牌后，直接以稳定的 `(issuer, user_id)` 建立/绑定灵窗成员档案，继承其唯一的他山成员昵称并签发本机设备令牌；
  4. **严格解耦**：未配置 `TASHAN_AUTH_VERIFY_URL` 的外部独立部署实例，自动隐藏该入口，继续沿用 MIT 零依赖邀请码模式。

### B2. 桌宠「小玉」兼做 `tashancli` 的温柔桌面触角（只读轻提醒）

- **现状痛点**：`tashancli` 作为纯终端工具，成员在写代码/做科研时很难第一时间感知有需要自己审批的秘书代办（`tashan approvals` 里的 `pending` 项）或重要 Skill 安全更新。
- **薄桥设计**：
  1. 在 `GET /api/pet-summary` 中预留可选只读字段 `org_notices`（默认空）：
     ```json
     "org_notices": {
       "pending_approvals": 1,
       "latest_title": "飞书会议纪要写入待审批",
       "action_url": "https://..."
     }
     ```
  2. 当 `pending_approvals > 0` 时，桌面右下角的「小玉」像提示「灵窗传书」一样轻声浮现一条克制的气泡，点开即可一键跳转审批页或复制 `tashan approvals get <JOB_ID>` 给本地 AI；
  3. **安全边界不变**：组织密钥、飞书/腾讯会议凭据与原文全部留在 `tashancli` 云端，**绝不下放到灵窗或成员电脑本地**，小玉只读脱敏后的计数与标题摘要。

---

## 三、下一步与 `tashancli` 维护者（房泽锐）对齐的 3 个具体接口点

1. **Skill 目录上架**：确认 `skills/tashan-lingchuang/SKILL.md` 提报至 `tashan-skills` 的命名空间与审核流程；
2. **统一身份验签（B1）**：确认 TopicLab / `tashancli` 侧可供灵窗服务端做只读验签的 `whoami` 端点、返回字段（`user_id`、`display_name`）及短期令牌有效期；
3. **只读待审批计数（B2）**：确认 `tashancli` 是否提供一个轻量的只读摘要接口（仅返回当前成员 `pending` 审批数与脱敏标题，不返回正文与密钥）。
