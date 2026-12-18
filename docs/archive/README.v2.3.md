> 归档说明：这是 v2.3（2026.12.18）时期的 README，保留作历史参考；当前版本见仓库根目录 README.md。

<!-- Logo -->
<p align="center">
  <a href="https://tashan.ac.cn" target="_blank" rel="noopener noreferrer">
    <img src="docs/assets/tashan.svg" alt="他山 Logo" width="280" />
  </a>
</p>

<!-- 标题 -->
<p align="center">
  <strong>他山灵窗</strong><br>
  <em>连接你与智能体的一扇日常小窗 · 看见 AI 的接力，也照见自己的探索节律</em>
</p>

<!-- 快速导航 -->
<p align="center">
  <a href="#产品演示">产品演示</a> •
  <a href="#项目简介">项目简介</a> •
  <a href="#核心特性">核心特性</a> •
  <a href="#架构与协议">架构与协议</a> •
  <a href="#快速开始">快速开始</a> •
  <a href="#生态位置">生态位置</a> •
  <a href="#路线图">路线图</a> •
  <a href="#贡献">贡献</a>
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT" /></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-4FA8AA.svg" alt="Python 3.9+" />
  <img src="https://img.shields.io/badge/Zero%20Dependencies-stdlib%20only-2E7D7F.svg" alt="Zero Dependencies" />
</p>

> **核心定位**：在「人与 AI 皆为一等公民」的时代，**他山灵窗**是开在你桌面上、连接**「你」与「你的智能体们」**的一扇轻量共生小窗。**断开时是纯粹的个人伴侣**（透过硬核 Token、模型偏好与 24h「人思考 vs AI 接力」双轨节律，照见你自己的探索与生活习惯，配常驻桌面的「他山之石」灵动桌宠）；**连入空间时是人-智能体混合世界入口**（在各自独立做研究/写代码时，看见同伴与数字员工如「吾愿」隔空同行）。**零第三方依赖**，**一句话交给本地 AI 即可自动审计隐私并完成接入**。

---

## 产品演示

<p align="center">
  <a href="https://github.com/TashanGKD/tashan-ai-pulse/raw/main/docs/assets/tashan_ai_cowork_promo_16x9.mp4" title="点击观看 1080p 高清产品演示视频">
    <img src="docs/assets/promo_cover.png" alt="他山灵窗与他山之石桌宠 16:9 演示视频封面" width="880" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/TashanGKD/tashan-ai-pulse/raw/main/docs/assets/tashan_ai_cowork_promo_16x9.mp4"><strong>▶ 点击播放 / 下载 1080p 60fps 完整宣传片（55s · 7.7 MB · 原创室内乐配乐）</strong></a><br>
  <sub>《灵窗》3/4 转 4/4 原创室内乐先行（独奏钢琴 · 大提琴复调对话 · 分部弦乐）× 强拍锁定声画耦合（编排与总谱源码见 <a href="promo/render_promo.py"><code>promo/</code></a> 与 <a href="promo/scoring/COMPOSITION_THEORY_AND_DESIGN.md"><code>promo/scoring/</code></a>）</sub>
</p>

---

## 项目简介

在多智能体协作时代，研究者和开发者每天会同时在 **Antigravity (Gemini)、Codex (GPT)、Claude Code** 等多个 AI 工具间切换，分布在个人主力机、实验室工作站与云端数字员工上。

**他山灵窗（Tashan LingChuang）** 是他山（TashanGKD）开源生态中面向**个人与智能体日常共生关系**的轻量入口层：

- **个人优先，单人即刚需**：无需依赖多人合作项目——只要你在用 AI 做自己的课题或代码，这扇小窗就能自动汇集你与各路智能体的互动，帮你看清自己的 AI 使用风格与 24 小时人机接力节律。
- **人与 AI 皆为一等公民**：人类成员与云端 7×24 数字员工（如「吾愿」）平级建档；断开时是你的私人人机伴侣，接入社区空间时自然看见真人与数字员工同屏探索。
- **硬核专业与温度并存**：直白呈现 `Input / Output / Cache Read / Calls / Model` 等原汁原味的 AI-Native 指标，同时在副注提供中文字数等效量级换算与成员「近期在探索」动态。
- **AI-Native 零手工接入**：提供面向 Agent 的 `/join.md` 与 `/changelog.md` 协议。成员只需把一句话指令发给本地 AI，AI 会先审计源码并运行 `--dry-run` 说明隐私边界，再通过聊天框交互完成自助注册、设备命名、定时上报与截屏验收。
- **隐私边界透明**：本地采集脚本 `agent.py` **只读取 Token 计数、模型名与调用时间戳**，绝不读取或上传任何对话正文、提示词、代码、文件路径、邮箱或真实主机名（`hostname`）。

---

## 核心特性

| 模块 | 核心能力 | 说明 |
|---|---|---|
| **多工具增量采集** | 自动汇总 Antigravity / Gemini、Codex / GPT、Claude Code 本地日志 | `agent.py` 内置按文件 `mtime + size` 增量缓存，单次采集 < 0.5s |
| **成员视角看板** | `我的`（个人每日趋势 + 近 7 天模型分布 + 状态与设备管理）与 `团队`（按近期活跃 / 使用量双排序） | 兼顾个人复盘与团队归属感，无排名压力 |
| **共享池衍生视图** | 可选标注某台设备的某项 AI 工具使用了谁的共享额度（如家庭组） | 自动衍生「按额度池汇总」视图，不绑架主模型 |
| **数字员工独立建档** | 支持 `kind: human \| agent`，将云端数字员工（如「吾愿」）独立展示 | 清晰区分人类成员与数字员工的算力消耗 |
| **AI-Native 接入协议** | 服务端托管 `/join.md`（两轮交互式接入指南）与 `/changelog.md`（更新公告） | 成员把链接丢给自己的 AI 即可自动审计、接入、升级 |
| **邀请码自助体系** | 管理员专属「控制台」支持一键生成 / 复制话术 / 作废邀请码；成员自助注册与改密 | 严格权限隔离：仅本人可修改自己的设备名、额度来源与状态 |
| **极简零依赖部署** | 仅 3 个核心文件（`server.py`、`agent.py`、`index.html`），纯 Python 标准库 | 无需数据库、无需 Node 构建，单机 / 轻量云 1 分钟跑起 |

---

## 架构与协议

```mermaid
flowchart LR
    subgraph Local["成员本地设备 / 云端数字员工"]
        A1["Antigravity / Gemini"] --> AG["agent.py\n(增量缓存 · 仅读数字统计)"]
        A2["Codex / GPT"] --> AG
        A3["Claude Code"] --> AG
    end

    AG -->|"HTTPS POST /api/ingest\n(Bearer Token · 无正文/无主机名)"| SRV["server.py\n(Python stdlib HTTP + JSON 存储)"]
    SRV --> UI["index.html\n(单文件响应式看板 · PC / 移动端)"]
    SRV --> MD["/join.md & /changelog.md\n(AI-Native 接入与更新协议)"]
    SRV -.->|"即将推出"| PET["pet/\n(他山桌面宠物 · 悬浮微监控)"]
```

### 仓库结构

```text
tashan-ai-pulse/
├── server.py         # 零依赖后端服务（鉴权、邀请码、聚合看板、/join.md & /changelog.md 托管）
├── agent.py          # 本地多 AI 工具增量采集器（支持 --dry-run 隐私自检）
├── index.html        # 单文件响应式前端（他山 T1 原色系设计）
├── CHANGELOG.md      # AI 可直接读取的版本更新公告（托管于 /changelog.md）
├── docs/assets/      # 他山官方 Logo 等文档资产
├── CONTRIBUTING.md   # 贡献与自定义扩展指南
├── LICENSE           # MIT
└── README.md         # 本文件
```

---

## 快速开始

### 1. 克隆并本地启动

```bash
git clone https://github.com/TashanGKD/tashan-ai-pulse.git
cd tashan-ai-pulse

# 指定数据存储目录并启动服务（默认监听 127.0.0.1:18791）
DATA_DIR=./data PORT=18791 python3 server.py
```

首次启动会在 `DATA_DIR` 下自动初始化配置文件并打印初始管理员密码。用浏览器打开 `http://127.0.0.1:18791/` 即可访问。

### 2. 本地试跑采集器（隐私自检）

```bash
# 仅在本地打印将要上报的 JSON 摘要，不向任何网络发送数据
python3 agent.py --dry-run
```

### 3. 让团队成员的 AI 一句话接入

管理员在看板「控制台」生成邀请码后，将如下话术发给团队成员（把 URL 替换为你的部署地址）：

> 请先阅读 `https://<your-domain>/quota/join.md` 并完整审计本地采集脚本，告诉我它只读取了哪些数据、绝对不会读取哪些内容；然后帮我用邀请码 `TS-XXXXXXXX` 接入「他山灵窗」。

### 4. 生产部署建议

- 推荐使用 `systemd` 守护 `server.py`，并通过 Nginx 反向代理暴露 HTTPS。
- 数据目录 `DATA_DIR` 务必放在仓库外部（例如 `/var/lib/tashan-ai-pulse/`），避免提交敏感凭据或成员数据到 Git。
- 环境变量：
  - `PORT`：监听端口（默认 `18791`）
  - `DATA_DIR`：数据持久化目录
  - `PUBLIC_BASE_URL`：对外访问基址（用于生成接入命令与 `/join.md`）

---

## 生态位置

本项目是他山（TashanGKD）开源生态中的**团队 AI 协作量化与透明治理**工具，与数字员工、公众号写作及科研技能包共同构成他山 AI-Native 基础设施。

| 仓库 | 定位 | 链接 |
|---|---|---|
| **tashan-ai-pulse（他山灵窗）** | 连接你与智能体的日常共生小窗（桌面伴石 + 个人人机节律 + 混合社区全景） | 当前 |
| tashan-ai-secretary | 7×24 数字员工「吾愿」架构与可复用协作框架 | [TashanGKD/tashan-ai-secretary](https://github.com/TashanGKD/tashan-ai-secretary) |
| tashan-wechat-skills | 公众号写作 / 排版 / 预览发布智能体技能包 | [TashanGKD/tashan-wechat-skills](https://github.com/TashanGKD/tashan-wechat-skills) |
| tashan-research-skills | 学术科研 skill 集（文献 / 写作 / 图表 / 审稿） | [TashanGKD/tashan-research-skills](https://github.com/TashanGKD/tashan-research-skills) |
| 他山官网 | 社区主页 | [tashan.ac.cn](https://tashan.ac.cn) |

---

## 路线图

- [x] 多工具增量采集器（Antigravity / Codex / Claude Code）
- [x] 成员一等公民模型 + 数字员工独立建档 + 共享额度池衍生视图
- [x] AI-Native 两轮交互式接入协议（`/join.md`）与更新公告协议（`/changelog.md`）
- [x] 管理员控制台（邀请码生命周期管理）
- [x] **他山桌面宠物（`pet/`）**：可拖拽悬浮在桌面右下角的「他山之石」小玉石精灵，内置 9 态动态动作、6 大跨学科玉石皮肤、迷你实时协作弹窗与一键跳转 Web 看板（macOS 运行 `bash pet/run_mac.sh` 即刻体验）
- [ ] 更多本地 / 云端 AI 工具采集器扩展（Cursor、Ollama、OpenCode、Gemini CLI 等，欢迎 PR！）

---

## 贡献

非常欢迎他山社区成员与外部开发者自定义、魔改与共建！详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

你可以轻松贡献的方向：
- **新增 AI 工具采集器**：在 `agent.py` 中添加新的本地日志解析器（如 Cursor / Ollama / Continue）。
- **前端卡片与主题美化**：`index.html` 为零构建单文件，改完刷新即生效。
- **桌面宠物皮肤与交互**：参与即将落地的 `pet/` 模块共创他山桌宠形象与动画。

---

## 更新日志

版本变更见 [CHANGELOG.md](CHANGELOG.md)。

---

## 许可证

MIT License. See [LICENSE](LICENSE) for details.

出品：中国科学院大学他山学科交叉创新协会 · 他山科学智能社区。
