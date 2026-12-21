# 小玉桌宠 · 双层自动更新协议（Mac & Windows 通用）

为了让全网所有 Mac / Windows 小玉用户无需手动 `git pull` 或重装即可第一时间用上新插件与新版桌宠，小玉采用**双层更新架构**：

---

## 第一层：插件商店云端免重启热同步（95% 的日常更新）

- **服务端真源**：`GET <server_base>/plugins/registry.json`（已开启 `Access-Control-Allow-Origin: *` 与 `Cache-Control: no-cache`）。
- **桌宠行为（[pet/ui/index.html](./ui/index.html) 已内置）**：
  1. 启动后 2.5 秒及每 5 分钟静默拉取云端 `registry.json`，并与本机 `window.__LOCAL_PLUGINS__` 按 `id` 合并（云端新增插件或版本号更高时优先采用云端项）。
  2. 检测到用户尚未见过的云端新插件时，在底部插件商店图标右上角亮起蓝色提示点，并在商店列表显示 `NEW` 标签。
  3. 用户点击打开云端新增插件时，直接加载 `<server_base>/plugins/<id>/widget.html` 与 `icon.svg`，**零重启、零手工操作**。

---

## 第二层：桌宠壳本体 `Restart to Update →` 一键自更新

- **服务端版本接口**：`GET <server_base>/api/pet-release`（已开启 `Access-Control-Allow-Origin: *`）：
  ```json
  {
    "ok": true,
    "version": "3.1.0",
    "notes": "...",
    "plugins_hash": "a1b2c3d4e5f6",
    "plugins_count": 3,
    "plugins_registry_url": "/plugins/registry.json",
    "mac": { "mode": "git_and_rebuild", "cmd": "git pull --ff-only origin main && bash pet/run_mac.sh" },
    "windows": { "mode": "release_download", "release_page": "https://github.com/TashanGKD/tashan-ai-pulse/releases/latest" }
  }
  ```
- **前端契约（[pet/ui/index.html](./ui/index.html) 已内置）**：
  1. 原生壳启动后向 WebView 注入 `window.__PET_VERSION__`（读取 `pet/VERSION`）与 `window.__SERVER_BASE__`。
  2. 前端启动后及每 15 分钟轮询 `/api/pet-release`，当云端 `version > __PET_VERSION__` 时，在面板顶部自动显示蓝色胶囊按钮 **`Restart to Update →`**。
  3. 用户点击后，前端向原生壳发送消息：`{ type: "restartToUpdate", targetVersion, release }`。
- **各端原生壳实现**：
  - **macOS (`TashanPet.swift`)**：已实现 `triggerSelfUpdateAndRestart()`——拉起脱离主进程的后台脚本执行 `git pull --ff-only origin main && bash pet/run_mac.sh`，自动重新编译并平滑重启小玉。
  - **Windows** 在编译时读入 `pet/VERSION`，由 WPF 直接请求目录和版本接口。用户点击更新后，客户端只从官方仓库匹配的 `v<目标版本>` 标签获取 `SHA256SUMS.txt`。仅支持 `TashanPet.exe` 与 `TashanStone-Windows-x64.exe`。优先下载与本机同名的附件，仅在清单缺少该名称时才选另一名称。按实际附件名核对唯一的 SHA-256 记录，再检查程序集名 `TashanPet` 和版本。校验失败即停止。安装时保留本机文件名和旧版备份，启动调用失败时回退。若新进程启动后闪退，参见 [手动恢复说明](README.md#windows-插件与更新)。桌宠不运行外部更新脚本。
