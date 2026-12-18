<div align="center">
  <img src="./icon.svg" width="64" height="64" alt="他山组织 CLI 图标" />
  <h1>他山组织 CLI</h1>
  <p><strong>把组织身份、技能速搜与审批待办收进小玉，告别背命令。</strong></p>
  <p>
    <code>v0.2.0</code> ·
    <span>分类：组织协作</span> ·
    <span>作者：房泽锐 &amp; 他山社区</span> ·
    <a href="./DESIGN.md">设计档案</a> ·
    <a href="https://github.com/TashanGKD/tashancli">上游 CLI 仓库</a> ·
    <a href="../README.md">返回插件商店</a>
  </p>
</div>

<br />

<div align="center">
  <img src="./assets/preview.png" width="268" alt="他山组织 CLI 小玉微窗实机预览" />
  <br />
  <sub>小玉（桌宠）实机微窗：顶部组织身份核验 · 中部技能速搜与一键交给 AI · 底部待办微条与折叠命令行</sub>
</div>

---

## 为什么做这款插件

他山社区已有强大的组织级命令行工具 [TashanGKD/tashancli](https://github.com/TashanGKD/tashancli)，负责统一身份认证、组织技能检索、知识同步与审批工作流。但日常科研与协作时，频繁切去终端敲子命令和 `--json` 参数依然有记忆负担。

在生态群讨论中，房泽锐提出了一个极其精准的架构判断：**不要把 `tashancli` 硬写进灵窗主干，而应将其作为一款独立插件挂载进灵窗。** 于是有了这款「无命令行可视化小助手」——让非技术背景的伙伴也能在小玉里一秒查技能、看待办，让开发伙伴依然随时可以展开底层命令。

---

## 核心体验

- **顶部组织身份自动核验**：打开微窗即通过只读白名单调用 `tashan whoami --json`，亮起绿灯显示当前成员身份；若尚未登录，一键复制 `tashan login` 引导完成认证。
- **关键词直搜组织技能，一键「交给 AI」**：输入「会议纪要」「排版」「文献」等关键词，实时检索团队沉淀的组织技能；点击结果右侧「交给 AI」，自动复制标准化调用指令，直接粘进任何对话窗即可开干。
- **底部审批待办静默提醒**：平时安静收在底部微条，显示当前组织待审批代办数量，不弹窗、不打断。
- **极客命令行抽屉（默认折叠）**：点击底部「命令行 ▾」，按需展开 `统一登录 / 查看身份 / 同步引导 Skill / 可用组织动作` 四个高频快捷指令。

---

## 安全边界与权限声明

本插件严格遵循**最小权限与零任意命令执行**原则：

- `readonly_cli`：仅允许通过宿主 Swift / 桌面端硬编码的**只读白名单**调用以下三条命令，绝不透传任意 Shell 拼接字符串：
  - `tashan whoami --json`
  - `tashan skills search <单行安全关键词> --json`
  - `tashan actions list --json`
- `clipboard`：仅在用户主动点击「交给 AI」或复制命令时写入剪贴板。
- `open_url` / `pet_bubble`：用于直达上游文档与同步待办摘要。

---

## 版本演进

- **`v0.2.0`**（2026-12-19）：完成方案 2A 无命令行小助手（`widget.html`）、Mac 宿主只读 CLI 白名单桥接、`onLingChuangBridgeReady` 即时身份刷新、专属圆角方标 `icon.svg` 与独立产品主页。
- **`v0.1.0`**（2026-12-19）：完成 `TashanGKD/tashancli` 源码研读、2A/2B 前端交互方案对比与安全边界定稿（详见 [DESIGN.md](./DESIGN.md)）。
