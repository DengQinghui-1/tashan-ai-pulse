<div align="center">
  <img src="./store-icon.svg" width="44" height="44" alt="小玉插件商店" />
  <h1>他山之石 · 小玉插件商店</h1>
  <p><strong>他山之石，可以攻玉——让每一款小而美的人机共生能力，都以独立作品的姿态住进桌角伙伴「小玉」。</strong></p>
  <p>
    <a href="#内核与插件两层架构">两层架构与兼容契约</a> ·
    <a href="#精选上架作品">精选上架</a> ·
    <a href="#商店哲学">商店哲学</a> ·
    <a href="#独立作品包规范">作品包规范</a> ·
    <a href="#提交你的第一款插件">上架指南</a> ·
    <a href="../README.md">返回小玉主仓</a>
  </p>
</div>

---

## 内核与插件两层架构

为了让每一位开发者一眼看清**「什么属于稳定不变的小玉内核，什么属于可自由发挥的插件层，以及如何保证向后兼容」**，小玉严格遵循以下两层分层契约：

```text
┌────────────────────────────────────────────────────────────────────────┐
│              插件 / 小程序层（按需开启 · 独立迭代 · 可日抛）              │
│   [tashancli]   [微信/Agent雷达]   [古典专注曲库]   [个人/AI画像]   [小游戏/文创] │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │  极简插件契约（plugin.json · schema: 1）
                                    │  仅开放 4 个标准槽位：
                                    │  ① 小玉网页卡片  ② 小玉轻气泡  ③ 本地命令/API  ④ 权限声明
┌───────────────────────────────────┴────────────────────────────────────┐
│                  他山之石内核（永远极简 · 零依赖 · 稳定不变）             │
│   1. 统一主体身份（人唯一昵称 / 数字员工 / 设备与智能体框架属性）           │
│   2. 桌面与网页宿主壳（小玉桌宠 macOS/Win + 网页小玉空间）                 │
│   3. 人/AI 节律底座（只传纯数字的 24h 双轨统计与离线摘要）                 │
│   4. 异步消息总线（L1/L2 分级传书 + 防刷屏熔断 + 防注入隔离）              │
└────────────────────────────────────────────────────────────────────────┘
```

### 兼容性三条铁律（开发前必读）

1. **内核不动、插件即插即用**：插件不得修改 `server.py` / `agent.py` / `pet/` 的内核逻辑，所有能力均通过 `plugins/<plugin-id>/plugin.json` 与宿主注入的 `window.LingChuangBridge`（保持向后兼容的桥接对象名）接入。
2. **契约版本声明（`schema: 1`）**：每个插件必须在 `plugin.json` 中显式声明 `"schema": 1` 与最小 `permissions` 列表；内核升级时保持 `schema: 1` 接口向后兼容，确保老插件零修改继续运行。
3. **沙箱隔离与安全底线**：每个插件的 `widget.html` 运行在独立的沙箱微窗中，后端静态托管严格防路径穿越；需要执行本机命令时，仅允许通过宿主硬编码的只读白名单桥接（`runWhitelistedCli`），绝不允许任意 Shell 拼接执行。

---

## 精选上架作品

这里的每一个子目录都是一名社区开发者独立设计、独立演进的**小玉小程序**——拥有自己的专属图标、独立版本、实机截图与产品主页，并可直接本地缓存运行在 **小玉桌宠** 与 **网页小玉空间** 中。

<table>
  <thead>
    <tr>
      <th width="56">图标</th>
      <th width="210">作品与简介</th>
      <th>实机预览</th>
      <th width="135">版本与作者</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td align="center">
        <a href="./classical-radio/README.md">
          <img src="./classical-radio/icon.svg" width="44" height="44" alt="古典专注曲库" />
        </a>
      </td>
      <td>
        <a href="./classical-radio/README.md"><strong>古典专注曲库</strong></a><br />
        <sub>音乐与氛围</sub><br /><br />
        桌面上的黑胶室内乐唱机，陪你科研、编码与片刻留白。支持昼夜双唱机风格一键切换、落针唱臂与纯本地零延迟播放。<br /><br />
        <a href="./classical-radio/README.md">产品主页 →</a> ·
        <a href="./classical-radio/DESIGN.md">设计档案</a>
      </td>
      <td align="center">
        <a href="./classical-radio/README.md">
          <img src="./classical-radio/assets/preview_day.png" width="160" alt="古典专注曲库 浅色玉石唱机" />
          <img src="./classical-radio/assets/preview_night.png" width="160" alt="古典专注曲库 暖黛黑胶剧场" />
        </a>
      </td>
      <td>
        <code>v0.3.0</code><br />
        <sub>郑博元 &amp; 孙宇涵</sub><br /><br />
        <sub>权限：本地音频、小玉气泡</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="./tashancli/README.md">
          <img src="./tashancli/icon.svg" width="44" height="44" alt="他山组织 CLI" />
        </a>
      </td>
      <td>
        <a href="./tashancli/README.md"><strong>他山组织 CLI</strong></a><br />
        <sub>组织协作</sub><br /><br />
        把组织身份、技能速搜与审批待办收进小玉，告别背命令。搜索结果一键「交给 AI」，并采用严格只读白名单桥接。<br /><br />
        <a href="./tashancli/README.md">产品主页 →</a> ·
        <a href="./tashancli/DESIGN.md">设计档案</a>
      </td>
      <td align="center">
        <a href="./tashancli/README.md">
          <img src="./tashancli/assets/preview.png" width="176" alt="他山组织 CLI 实机预览" />
        </a>
      </td>
      <td>
        <code>v0.2.0</code><br />
        <sub>房泽锐 &amp; 他山社区</sub><br /><br />
        <sub>权限：只读 CLI、剪贴板</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="./digital-employee/README.md">
          <img src="./digital-employee/icon.svg" width="44" height="44" alt="他山数字员工" />
        </a>
      </td>
      <td>
        <a href="./digital-employee/README.md"><strong>他山数字员工</strong></a><br />
        <sub>效率工具</sub><br /><br />
        凭邀请码一键接入他山数字员工闭源底座，后端签发 15 分钟一次性签名包并一键「交给 AI」自动装好。<br /><br />
        <a href="./digital-employee/README.md">产品主页 →</a> ·
        <a href="./digital-employee/DESIGN.md">设计档案</a>
      </td>
      <td align="center">
        <a href="./digital-employee/README.md">
          <img src="./digital-employee/assets/preview.png" width="176" alt="他山数字员工实机预览" />
        </a>
      </td>
      <td>
        <code>v0.1.0</code><br />
        <sub>他山社区</sub><br /><br />
        <sub>权限：剪贴板、打开链接、小玉气泡</sub>
      </td>
    </tr>
  </tbody>
</table>

---

## 商店哲学

我们不是在给一个监控面板塞进零散脚本，而是在构建 **「人机共生桌面入口」上的开源小程序生态**：

1. **桌宠优先，交互给人看**：网页是配置与浏览的后台，真正陪伴日常的是桌面右下角的小玉。每一款上架插件都必须具备克制、精致、面向真实用户的可视化小窗（`widget.html`），而不是把黑框终端原样丢给用户。
2. **每个插件都是一件独立作品**：小玉内核保持极简核心（人机节律统计 + 桌面伴石 + 异步消息总线）；音乐、CLI、待办、休息提醒、桌面小游戏等百花齐放的能力全部按插件挂载，各自拥有独立版本号、专属圆角图标、独立 `README.md` 与演进历史。
3. **默认本地缓存，零云端侵入**：插件代码与资源随本地仓库缓存，不依赖云端中转；所有系统能力均通过宿主白名单显式声明，绝不越权。

---

## 独立作品包规范

每款上架商店的插件位于 `plugins/<plugin-id>/` 下，结构清晰、完全自洽：

```text
plugins/<plugin-id>/
├── icon.svg          # 专属圆角方标 App Icon（64×64 SVG，GitHub / 网页商店 / 小玉三处共用）
├── plugin.json       # 插件清单（schema、名称、分类、版本、作者、面向用户的一句话标语、截图与权限）
├── README.md         # 面向真实用户的产品主页（实机截图、创作缘起、交互亮点、版本记录）
├── DESIGN.md         # （推荐）设计思考、候选项 A/B 推演与演进档案
├── assets/           # 实机预览截图（供商店与产品主页展示）
└── widget.html       # 桌宠端独立可视化微窗（建议按 282×268 桌面比例精雕）
```

### 4 个标准槽位

| 槽位 | 作用 | 典型用途 |
| :--- | :--- | :--- |
| `web_card` | 网页小玉空间的商店展示卡与快捷区 | 浏览插件、查看截图、开关启用、同步配置 |
| `pet_bubble` | 联动小玉头顶状态气泡 | 显示「正在聆听 · 庭前小叙」或「有 1 条待审批代办」 |
| `cli_bridge` | 宿主受控的只读命令行 / API 白名单桥接 | 安全执行 `tashan whoami --json`、`tashan skills search` |
| `permissions` | 最小权限显式声明 | 声明 `audio_playback`、`pet_bubble`、`readonly_cli`、`clipboard`、`open_url` |

*(注：在桌宠端，插件同时通过 `widget` 字段提供独立的可视化微窗 `widget.html`，通过宿主注入的 `window.LingChuangBridge` 与上述槽位通信。)*

### `plugin.json` 核心字段

```json
{
  "schema": 1,
  "id": "your-plugin-id",
  "name": "你的插件名称",
  "category": "效率工具",
  "version": "0.1.0",
  "author": "你的署名",
  "icon_svg": "plugins/your-plugin-id/icon.svg",
  "tagline": "一句面向真实用户的凝练介绍（不超过 28 字）",
  "description": "完整介绍，展示在网页插件商店与详情区。",
  "widget": "plugins/your-plugin-id/widget.html",
  "screenshots": ["plugins/your-plugin-id/assets/preview.png"],
  "permissions": ["pet_bubble"],
  "homepage": "https://github.com/TashanGKD/tashan-ai-pulse/tree/main/plugins/your-plugin-id",
  "readme": "plugins/your-plugin-id/README.md"
}
```

---

## 提交你的第一款插件

欢迎每一位伙伴把自己的灵感做成小玉上的常驻作品：

1. 在 `plugins/` 下新建你的插件目录（参考 [classical-radio](./classical-radio/) 或 [tashancli](./tashancli/)）；
2. 为你的作品绘制一枚专属 `icon.svg`，并截取至少一张清晰的实机运行图放进 `assets/`；
3. 像写一款独立 App 的官网一样认真写好你的 `README.md`；
4. 在 [registry.json](./registry.json) 中登记你的插件条目，提交 PR —— 合并后，所有伙伴更新本地仓库即可在小玉插件商店与网页商店中看到你的作品。

> 架构总蓝图见 [v3.0 桌宠优先插件化架构总蓝图](../docs/V3_PET_FIRST_PLUGIN_ARCHITECTURE.md) · 他山出品。
