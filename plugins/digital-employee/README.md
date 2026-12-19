<div align="center">
  <img src="./icon.svg" width="64" height="64" alt="他山数字员工图标" />
  <h1>他山数字员工</h1>
  <p><strong>凭邀请码一键接入他山数字员工底座，交给本地 AI 自动装好。</strong></p>
  <p>
    <code>v0.1.0</code> ·
    <span>分类：效率工具</span> ·
    <span>作者：他山社区</span> ·
    <a href="./DESIGN.md">设计档案</a> ·
    <a href="../README.md">返回插件商店</a>
  </p>
</div>

<br />

<div align="center">
  <img src="./assets/preview.png" width="268" alt="他山数字员工小玉微窗实机预览" />
  <br />
  <sub>小玉（桌宠）实机微窗：顶部授权状态 · 输入邀请码验证 · 一键复制给本地 AI 自动安装</sub>
</div>

---

## 为什么做这款插件

他山数字员工底座为社区与组织成员提供完整的眼、手、耳与跨机通道能力，但数字员工核心代码属于**组织闭源授权资产**，不适合直接公开源码仓或让成员手工折腾私有仓库权限。

通过这款「小玉」开源插件，我们实现了**「入口开源、内核闭源、授权可控、零门槛部署」**：

- **在小玉里直接激活**：无需记任何网址或 Git 凭据，打开插件输入组织颁发的邀请码（如 `TSDE-XXXX-XXXX`）即可校验授权；
- **零源码服务端 + 原生闭源二进制**：全套眼/手/耳/跨机通道器官均在私有仓库通过 Nuitka 编译为 `macos-arm64` / `linux-x64` / `windows-x64` 单一原生二进制 `tashan-de`，校验通过后签发 15 分钟单次消费下载链接与 SHA256，并实行硬件设备指纹绑定 + 24 小时在线续租与一键吊销；
- **一键交给本地 AI（支持 Windows WSL2 本地常驻）**：点击「一键复制给我的 AI」，粘贴给本机的 Antigravity / Codex / Claude Code，由智能体自动完成下载、校验、`tashan-de activate` 设备激活、`tashan-de setup && tashan-de doctor` 体检上线；Windows 主力机还可通过 `tashan-de bootstrap-wsl init` 一键生成 WSL2 零服务器 7×24 本地常驻环境。

---

## 如何获取邀请码

本插件面向他山社区内部及受邀合作成员开放。如需申请授权邀请码，请联系他山社区管理员获取个人专属邀请码。

---

## 安全边界与权限声明

本插件严格遵循小玉 `schema: 1` 最小权限与零任意命令执行原则：

- `clipboard`：仅用于点击「一键复制给我的 AI」时将标准化安装指令写入剪贴板；
- `open_url`：用于打开插件说明文档；
- `pet_bubble`：用于在小玉头顶轻气泡提示「安装指令已复制」。
- 开源插件内不含任何闭源源码、私有 Token 或硬编码密钥。
