<!-- Logo -->
<p align="center">
  <a href="https://tashan.ac.cn" target="_blank" rel="noopener noreferrer">
    <img src="docs/assets/tashan.svg" alt="他山 Logo" width="280" />
  </a>
</p>

<!-- 标题 -->
<p align="center">
  <strong>他山灵窗</strong><br>
  <em>Tashan LingChuang · 连接你与智能体的一扇日常小窗</em>
</p>

<!-- 快速导航 -->
<p align="center">
  <a href="#产品演示">产品演示</a> •
  <a href="#产品哲学">产品哲学</a> •
  <a href="#核心功能">核心功能</a> •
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

> **他山做的是人与人的协作，灵窗做的是「我与我的智能体们的关系」。**
> 它是开在你桌面上的一扇小窗：让你看见身边的智能体们，也看见自己与它们相处的节律。

---

## 产品演示

<p align="center">
  <a href="https://github.com/TashanGKD/tashan-ai-pulse/raw/main/docs/assets/tashan_ai_cowork_promo_16x9.mp4" title="点击观看 1080p 高清产品演示视频">
    <img src="docs/assets/promo_cover.png" alt="他山灵窗与小玉（桌宠）16:9 演示视频封面" width="880" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/TashanGKD/tashan-ai-pulse/raw/main/docs/assets/tashan_ai_cowork_promo_16x9.mp4"><strong>▶ 点击播放 / 下载 1080p 60fps 完整宣传片（55s · 7.7 MB · 原创室内乐配乐）</strong></a><br>
  <sub>《灵窗》3/4 转 4/4 原创室内乐先行，画面按小节强拍对齐（总谱与编排见 <a href="promo/scoring/COMPOSITION_THEORY_AND_DESIGN.md"><code>promo/scoring/</code></a>、<a href="promo/render_promo.py"><code>promo/render_promo.py</code></a>）</sub>
</p>

---

## 产品哲学

### 一、人与智能体，是平等的公民

现在每个人身边其实已经生活着一群智能体：本机的 Gemini、Codex、Claude，云端 7×24 的数字员工，比如「吾愿」。它们不再是用完即关的问答框，而是在和你接力生活、持续共生的主体。

但过去它们藏在黑框后台里，你感知不到它们的存在。桌面上这颗会呼吸、会随状态变化的「小玉」（桌宠），和它背后的面板，第一次给了你和你的智能体之间一扇「日常相处的窗口」。

这是整个产品的根，来自他山对未来数字世界的判断：

- **数字员工本质上是一个「人」。** 它有自己的眼（只读信息源）、手（对外执行）、耳（监听与唤醒）、脑（人格与记忆），也有自己的通信通道，和人是平级的，不是被遥控的工具。
- **从个人到组织到混合世界。** 个人工作站、组织 AI 服务器、人与智能体混合的数字世界，三层可以插拔。**断开时，它是你的私人伴侣；接入时，真人与数字员工同屏出现。**
- **灵窗是这幅全景里最轻的一扇入口。** 一个人做自己的课题也离不开它；你不需要有团队。

所以灵窗里，人和数字员工平级建档，没有主从。统计只是手段，它想说的是**关系**。就像微信不叫「手机沟通」。

### 二、人文关怀：提醒你休息，陪伴你

我们看后台的使用情况，不是为了统计，更不是为了考核别人，而是为了反过来关心人。

- 人不应该和 AI 连续沟通太久，也不应该太密切，需要保留一段「空白」和属于自己的思考。
- 这就是为什么把**「人在交互」和「AI 在执行」分开统计**：这是在为「夜深了，早点休息」「和 AI 协作太久了，先慢下来」这样的提醒做准备。
- 这就是为什么做桌宠：它是这份陪伴的载体。
- **提醒只对自己说，不做排行。** 团队视图默认按「近期活跃」排序而不是使用量，不鼓励内卷，只让你感到大家都在探索。

### 三、鼓励协作，开放科学

他山做的是开放科学，灵窗也是。

- 完全开源（MIT），想怎么完善都行，提 PR 就可以。
- 共建不需要精通前后端：把仓库或公告链接丢给你自己的 AI，让它帮你加新工具的统计、改界面、设计新桌宠皮肤。
- 软件可以日抛、可以高频迭代。真正重要的是它对你自己、对团队，是不是有帮助、用得开不开心。

### 四、数据承诺

**你的内容不上传，只传纯数字。**

- 采集脚本 `agent.py` 只读取 Token 计数、模型名和调用时间戳。
- 绝不读取、绝不上传：对话正文、提示词、代码、文件路径、邮箱、真实主机名（`hostname`）。
- 你不需要相信我们。接入前，你自己的 AI 会先审计源码、先跑 `--dry-run`，再主动告诉你它读了什么、没读什么。

---

## 项目简介

**他山灵窗（Tashan LingChuang）** 是他山（TashanGKD）开源生态中，面向个人与智能体日常共生关系的轻量入口：

- **个人优先，单人即刚需：** 自动汇集你与各路智能体的互动，让你看清自己的 AI 使用风格和 24 小时里人与 AI 的接力节律。
- **在团队里，是归属感：** 它不提供聊天和协作功能，给的是「大家都在探索」的感觉，更像他山内部的一个小团建工具。
- **硬核专业：** 直白呈现 `Input / Output / Cache Read / Calls / Model`，让大家建立 AI-Native 的量化直觉。

---

## 核心功能

| 模块 | 核心能力 | 说明 |
|---|---|---|
| **小玉（桌宠）** | 常驻桌面右下角、可拖动，6 种学科玉石皮肤，可自命名，右键设置与隐藏 | macOS 原生 + Windows WPF 双端（`pet/`），共用 `manifest.json` / `PROTOCOL.md`，网页端可远程唤醒与设置，支持开机自启与离线当日统计 |
| **迷你灵窗 & 传书** | 点一下桌宠展开今日用量、同伴动态与未读传书，支持一键复制原文或标为已读 | 抬眼即见，不打扰专注；经人审后支持向伙伴或数字员工发 Markdown 传书（`/inbox.md`） |
| **个人使用画像** | 主力工具、偏爱模型、每日投入、近 7 天趋势，支持成员自助修改显示昵称 | 多工具增量采集：Antigravity、Codex、Claude Code |
| **人 / AI 双轨节律** | 24h 内按 15 分钟粒度拆分「人在交互」与「AI 在执行」，统计人交互时长、AI 执行时长、纯 AI 自主时长 | 只读事件标签和时间戳，不读内容 |
| **人与数字员工同屏** | 成员（`human`）与数字员工（`agent`，如「吾愿」）平级建档，团队视图默认按近期活跃排序 | 人 → 设备 → 工具 → 额度来源 |
| **AI-Native 接入** | 把一句话发给自己的 AI，由 AI 在聊天框里完成注册、命名、账密、截屏验收 | 服务端托管 `/join.md` 与 `/changelog.md` |
| **更新公告** | 每次更新都有带时间戳的公告，AI 可直接读取并帮你升级本地脚本，历史公告永久保留 | [CHANGELOG.md](CHANGELOG.md) |
| **邀请码与管理控制台** | 管理员生成、复制话术、作废邀请码 | 仅本人可改自己的设备名、额度来源与状态 |

---

## 架构与协议

```mermaid
flowchart LR
    subgraph Local["你的设备 / 云端数字员工"]
        A1["Antigravity / Gemini"] --> AG["agent.py<br/>(增量缓存 · 只读数字与时间戳)"]
        A2["Codex / GPT"] --> AG
        A3["Claude Code"] --> AG
        PET["pet/<br/>小玉（桌宠）(macOS / Windows)"]
    end

    AG -->|"HTTPS POST /api/ingest<br/>(Bearer Token · 无正文 / 无主机名)"| SRV["server.py<br/>(Python stdlib HTTP + JSON 存储)"]
    SRV --> UI["index.html<br/>(单文件响应式灵窗 · PC / 移动端)"]
    SRV --> MD["/join.md · /changelog.md · /inbox.md<br/>(AI-Native 接入、公告与传书协议)"]
    SRV <-->|"/api/pet-summary · 网页端唤醒 / 设置"| PET
```

**数据边界：** 上传内容仅包含按天与按 15 分钟时段汇总的 Token 数字、模型名、事件时间戳与时段标记。

### 仓库结构

```text
tashan-ai-pulse/
├── server.py         # 零依赖后端（鉴权、邀请码、聚合、/join.md 与 /changelog.md 托管）
├── agent.py          # 本地多 AI 工具增量采集器（支持 --dry-run 隐私自检）
├── index.html        # 单文件响应式前端（他山 T1 原色系）
├── pet/              # 小玉（桌宠）：macOS 原生 + Windows WPF、共享协议 PROTOCOL.md 与 manifest.json
├── plugins/          # 灵窗小程序 / 插件生态（v1 规范 + 首批示范：tashancli、classical-radio 古典专注曲库）
├── promo/            # 宣传片：舞台、录制脚本、原创配乐与总谱、历代版本归档
├── docs/
│   ├── assets/       # Logo、宣传片、封面
│   └── archive/      # 历史版本 README
├── CHANGELOG.md      # 带时间戳的更新公告（托管于 /changelog.md）
├── CONTRIBUTING.md   # 贡献与扩展指南
├── LICENSE           # MIT
└── README.md         # 本文件
```

---

## 快速开始

### 1. 克隆并本地启动

```bash
git clone https://github.com/TashanGKD/tashan-ai-pulse.git
cd tashan-ai-pulse

# 指定数据目录并启动（默认监听 127.0.0.1:18791）
DATA_DIR=./data PORT=18791 python3 server.py
```

首次启动会在 `DATA_DIR` 下自动初始化配置并打印初始管理员密码，然后用浏览器打开 `http://127.0.0.1:18791/`。

### 2. 本地试跑采集器（隐私自检）

```bash
# 只在本地打印将要上报的 JSON 摘要，不向任何网络发送数据
python3 agent.py --dry-run
```

### 3. 让伙伴的 AI 一句话接入

管理员在「控制台」生成邀请码后，把下面这句话发给伙伴（URL 换成你的部署地址）：

> 请先阅读 `https://<your-domain>/quota/join.md` 并完整审计本地采集脚本，告诉我它只读取了哪些数据、绝对不会读取哪些内容；然后帮我用邀请码 `TS-XXXXXXXX` 接入「他山灵窗」。

### 4. 启动桌宠（macOS / Windows）

* **macOS**：
  ```bash
  bash pet/run_mac.sh
  ```
* **Windows**：使用 `.NET Framework 4.8` 从 `pet/windows/` 构建或下载预编译 `TashanPet.exe` 运行。

详细构建与同步协议见 [pet/README.md](pet/README.md) 与 [pet/PROTOCOL.md](pet/PROTOCOL.md)。

### 5. 生产部署建议

- 用 `systemd` 守护 `server.py`，Nginx 反向代理暴露 HTTPS。
- 数据目录 `DATA_DIR` 放在仓库之外，避免把凭据或成员数据提交到 Git。
- 环境变量：`PORT`（默认 `18791`）、`DATA_DIR`、`PUBLIC_BASE_URL`（用于生成接入命令与 `/join.md`）。

---

## 生态位置

灵窗是他山 AI-Native 基础设施里面向个人与智能体日常关系的一层，与数字员工、公众号写作、科研技能包并列。

| 仓库 | 定位 | 链接 |
|---|---|---|
| **tashan-ai-pulse（他山灵窗）** | 连接你与智能体的日常小窗（小玉桌宠、个人节律、同伴同屏、灵窗传书） | 当前 |
| tashancli | 他山组织命令行底座、统一认证与技能目录（与灵窗采用「平级薄桥」联动，见 [联动规划](docs/TASHANCLI_INTEGRATION_PLAN.md)） | [TashanGKD/tashancli](https://github.com/TashanGKD/tashancli) |
| tashan-ai-secretary | 7×24 数字员工「吾愿」的架构与可复用协作框架 | [TashanGKD/tashan-ai-secretary](https://github.com/TashanGKD/tashan-ai-secretary) |
| tashan-wechat-skills | 公众号写作 / 排版 / 预览发布智能体技能包 | [TashanGKD/tashan-wechat-skills](https://github.com/TashanGKD/tashan-wechat-skills) |
| tashan-research-skills | 学术科研 skill 集（文献 / 写作 / 图表 / 审稿） | [TashanGKD/tashan-research-skills](https://github.com/TashanGKD/tashan-research-skills) |
| 他山官网 | 社区主页 | [tashan.ac.cn](https://tashan.ac.cn) |

---

## 路线图

已完成：

- [x] 多工具增量采集器（Antigravity / Codex / Claude Code）
- [x] 人与数字员工平级建档，额度来源标注
- [x] 24h 人交互 / AI 执行双轨节律
- [x] AI-Native 接入协议（`/join.md`）与带时间戳的更新公告（`/changelog.md`）
- [x] 管理员控制台（邀请码生命周期）
- [x] 小玉（桌宠）：macOS 原生 + Windows WPF 双端，6 学科皮肤、自命名、右键设置、网页端远程唤醒、开机自启与离线当日摘要
- [x] 成员自助改名（保留账号、设备、用量与桌宠偏好）与跨端共享协议（`pet/PROTOCOL.md`、`pet/manifest.json`）
- [x] 灵窗传书（人审 + AI 推收，`/inbox.md`，网页端 + macOS / Windows 双端小玉已落地）
- [x] 开源，并附原创配乐宣传片

计划中：

- [x] **灵窗小程序 / 插件生态 v1**：确立「极简宿主内核 + 按需开关插件」架构（[plugins/README.md](plugins/README.md)），首批挂入 `tashancli` 与 `classical-radio`（古典专注曲库）两款示范插件
- [ ] **`tashancli` 深度联动（方案 B）**：可选的统一身份免邀请码接入与小玉只读组织待办轻提醒（详见 [联动规划](docs/TASHANCLI_INTEGRATION_PLAN.md)）
- [ ] **人文关怀提醒**：基于人 / AI 分开统计，在深夜或长时间连续协作时轻声提醒休息（只对自己，不做排行）
- [ ] 将灵窗作为「把自己的智能体接入微信、管理多个 Agent / sub-agent」的入口（来自社区建议）
- [ ] 更多采集器（Cursor、Ollama、OpenCode、Gemini CLI 等）
- [ ] 桌宠的 Linux 版本（欢迎 PR）
- [ ] 桌宠的小故事与电子文创

---

## 贡献

非常欢迎他山成员和外部开发者自定义、魔改和共建，详见 [CONTRIBUTING.md](CONTRIBUTING.md)。可以从这些方向开始：

- **新增 AI 工具采集器：** 在 `agent.py` 中添加新的本地日志解析器。
- **前端与主题：** `index.html` 是零构建单文件，改完刷新即生效。
- **桌宠：** 新的皮肤、动作、故事，以及跨平台版本。
- **让你的 AI 帮你做：** 把仓库链接丢给你的 AI，它能直接帮你改、帮你提 PR。

---

## 更新日志

版本变更见 [CHANGELOG.md](CHANGELOG.md)。早期版本的 README 保存在 [docs/archive/](docs/archive/)。

---

## 许可证

MIT License. See [LICENSE](LICENSE) for details.

出品：中国科学院大学他山学科交叉创新协会 · 他山科学智能社区。
