<div align="center">
  <img src="./store-icon.svg" width="44" height="44" alt="他山灵窗插件商店" />
  <h1>他山灵窗 · 插件商店</h1>
  <p><strong>让每一款小而美的人机共生能力，都以独立作品的姿态住进「小玉（桌宠）」。</strong></p>
  <p>
    <a href="#精选上架作品">精选上架</a> ·
    <a href="#商店哲学">商店哲学</a> ·
    <a href="#独立作品包规范">作品包规范</a> ·
    <a href="#提交你的第一款插件">上架指南</a> ·
    <a href="../README.md">返回他山灵窗主仓</a>
  </p>
</div>

---

## 精选上架作品

这里的每一个子目录都是一名社区开发者独立设计、独立演进的**灵窗小程序**——拥有自己的专属图标、独立版本、实机截图与产品主页，并可直接本地缓存运行在 **小玉（桌宠）** 与 **灵窗网页后台** 中。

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
        <sub>权限：本地音频、桌宠气泡</sub>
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
  </tbody>
</table>

---

## 商店哲学

我们不是在给一个监控面板塞进零散脚本，而是在构建 **「人机共生桌面入口」上的开源小程序生态**：

1. **桌宠优先，交互给人看**：网页是配置与浏览的后台，真正陪伴日常的是桌面右下角的小玉。每一款上架插件都必须具备克制、精致、面向真实用户的可视化小窗（`widget.html`），而不是把黑框终端原样丢给用户。
2. **每个插件都是一件独立作品**：主仓库保持极简核心（人机节律统计 + 小玉桌宠 + 灵窗传书）；音乐、CLI、待办、休息提醒、桌面小游戏等百花齐放的能力全部按插件挂载，各自拥有独立版本号、专属圆角图标、独立 `README.md` 与演进历史。
3. **默认本地缓存，零云端侵入**：插件代码与资源随本地仓库缓存，不依赖云端中转；所有系统能力（如只读 CLI 调用、剪贴板、气泡状态）均通过宿主 `LingChuangBridge` 白名单显式声明，绝不越权。

---

## 独立作品包规范

每款上架商店的插件位于 `plugins/<plugin-id>/` 下，结构清晰、完全自洽：

```text
plugins/<plugin-id>/
├── icon.svg          # 专属圆角方标 App Icon（64×64 SVG，GitHub / 网页商店 / 桌宠三处共用）
├── plugin.json       # 插件清单（名称、分类、版本、作者、面向用户的一句话标语、截图与权限）
├── README.md         # 面向真实用户的产品主页（实机截图、创作缘起、交互亮点、版本记录）
├── DESIGN.md         # （推荐）设计思考、候选项 A/B 推演与演进档案
├── assets/           # 实机预览截图（供商店与产品主页展示）
└── widget.html       # 桌宠端独立可视化微窗（建议按 282×268 桌面比例精雕）
```

### 4 个标准槽位

| 槽位 | 作用 | 典型用途 |
| :--- | :--- | :--- |
| `widget` | 小玉（桌宠）内的独立沙箱可视化微窗 | 黑胶唱机、组织技能速搜器、番茄钟、桌面小游戏 |
| `web_card` | 灵窗网页后台的商店展示卡与快捷区 | 浏览插件、查看截图、开关启用、同步配置 |
| `pet_bubble` | 联动小玉头顶状态气泡 | 显示「正在聆听 · 庭前小叙」或「有 1 条待审批代办」 |
| `cli_bridge` | 宿主受控的只读命令行白名单桥接 | 安全执行 `tashan whoami --json`、`tashan skills search` |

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

欢迎他山社区的每一位伙伴把自己的灵感做成小玉上的常驻作品：

1. 在 `plugins/` 下新建你的插件目录（参考 [classical-radio](./classical-radio/) 或 [tashancli](./tashancli/)）；
2. 为你的作品绘制一枚专属 `icon.svg`，并截取至少一张清晰的实机运行图放进 `assets/`；
3. 像写一款独立 App 的官网一样认真写好你的 `README.md`；
4. 在 [registry.json](./registry.json) 中登记你的插件条目，提交 PR —— 合并后，所有伙伴更新本地仓库即可在小玉插件库与网页插件商店中看到你的作品。

> 架构总蓝图见 [v3.0 桌宠优先插件化架构总蓝图](../docs/V3_PET_FIRST_PLUGIN_ARCHITECTURE.md)。
