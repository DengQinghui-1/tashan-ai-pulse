import Cocoa
import WebKit
import Network

class PetPanel: NSPanel {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { false }
}

class AppDelegate: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate {
    var window: PetPanel!
    var webView: WKWebView!
    var statusItem: NSStatusItem!
    var refreshTimer: Timer?
    var localListener: NWListener?
    var lastCloudPrefsTs: String = ""

    let collapsedSize = NSSize(width: 284, height: 228)
    let expandedSize  = NSSize(width: 316, height: 530)
    var isExpanded = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.accessory)

        let screen = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let origin = NSPoint(
            x: screen.maxX - collapsedSize.width - 20,
            y: screen.minY + 18
        )
        let frame = NSRect(origin: origin, size: collapsedSize)

        window = PetPanel(
            contentRect: frame,
            styleMask: [.borderless, .nonactivatingPanel],
            backing: .buffered,
            defer: false
        )
        window.isOpaque = false
        window.backgroundColor = .clear
        window.hasShadow = false
        window.level = .floating
        window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        window.isMovableByWindowBackground = false
        window.hidesOnDeactivate = false

        let cfg = WKWebViewConfiguration()
        cfg.userContentController.add(self, name: "pet")
        cfg.preferences.setValue(true, forKey: "allowFileAccessFromFileURLs")

        webView = WKWebView(frame: NSRect(origin: .zero, size: collapsedSize), configuration: cfg)
        webView.autoresizingMask = [.width, .height]
        webView.setValue(false, forKey: "drawsBackground")
        webView.navigationDelegate = self

        window.contentView = webView
        window.orderFrontRegardless()

        setupMenuBar()
        startLocalControlServer()
        loadUI()

        refreshTimer = Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { [weak self] _ in
            self?.fetchAndPushData()
        }
    }

    func setupMenuBar() {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let btn = statusItem.button {
            btn.title = "◆"
            btn.toolTip = "他山灵窗 · 桌面伴石"
        }
        let menu = NSMenu()
        menu.addItem(NSMenuItem(title: "显示 / 隐藏桌宠", action: #selector(toggleVisible), keyEquivalent: ""))
        menu.addItem(NSMenuItem(title: "归位到右下角", action: #selector(resetPosition), keyEquivalent: ""))
        menu.addItem(NSMenuItem(title: "打开他山灵窗网页版", action: #selector(openDashboard), keyEquivalent: ""))
        menu.addItem(NSMenuItem.separator())
        menu.addItem(NSMenuItem(title: "立即刷新数据", action: #selector(manualRefresh), keyEquivalent: "r"))
        menu.addItem(NSMenuItem.separator())
        menu.addItem(NSMenuItem(title: "退出桌宠", action: #selector(quitApp), keyEquivalent: "q"))
        statusItem.menu = menu
    }

    @objc func toggleVisible() {
        if window.isVisible {
            window.orderOut(nil)
            pushPrefsToCloud(["visible": false])
        } else {
            window.orderFrontRegardless()
            pushPrefsToCloud(["visible": true])
        }
    }

    @objc func resetPosition() {
        let screen = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let sz = window.frame.size
        window.setFrameOrigin(NSPoint(x: screen.maxX - sz.width - 20, y: screen.minY + 18))
        window.orderFrontRegardless()
    }

    @objc func openDashboard() {
        if let u = URL(string: "https://preview.tashan.ac.cn/quota/") {
            NSWorkspace.shared.open(u)
        }
    }

    @objc func manualRefresh() {
        fetchAndPushData()
    }

    @objc func quitApp() {
        NSApp.terminate(nil)
    }

    func loadUI() {
        let petDir = resolvePetDir()
        let htmlURL = petDir.appendingPathComponent("ui/index.html")
        webView.loadFileURL(htmlURL, allowingReadAccessTo: petDir)
    }

    func resolvePetDir() -> URL {
        if let env = ProcessInfo.processInfo.environment["TASHAN_PET_DIR"], !env.isEmpty {
            return URL(fileURLWithPath: env)
        }
        let exeURL = URL(fileURLWithPath: CommandLine.arguments[0]).resolvingSymlinksInPath()
        // If binary is in pet/mac/TashanPet, parent.parent is pet/
        return exeURL.deletingLastPathComponent().deletingLastPathComponent()
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        fetchAndPushData()
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], let type = body["type"] as? String else { return }
        switch type {
        case "startDrag":
            if let evt = NSApp.currentEvent {
                window.performDrag(with: evt)
            }
        case "resize":
            let expanded = (body["expanded"] as? Bool) ?? false
            resizeWindow(expanded: expanded)
        case "openUrl":
            if let s = body["url"] as? String, let u = URL(string: s) {
                NSWorkspace.shared.open(u)
            }
        case "refresh":
            fetchAndPushData()
        case "hide":
            window.orderOut(nil)
            pushPrefsToCloud(["visible": false])
        case "savePrefs":
            var payload: [String: Any] = [:]
            if let nm = body["name"] as? String { payload["name"] = nm }
            if let sk = body["skin"] as? String { payload["skin"] = sk }
            if let vis = body["visible"] as? Bool { payload["visible"] = vis }
            pushPrefsToCloud(payload)
        case "resetPos":
            resetPosition()
        case "copyText":
            if let txt = body["text"] as? String, !txt.isEmpty {
                let pb = NSPasteboard.general
                pb.clearContents()
                pb.setString(txt, forType: .string)
            }
        case "markMessageRead":
            if let msgId = body["id"] as? String, !msgId.isEmpty {
                markMessageRead(id: msgId)
            }
        case "quit":
            NSApp.terminate(nil)
        default:
            break
        }
    }

    func resizeWindow(expanded: Bool) {
        guard expanded != isExpanded else { return }
        isExpanded = expanded
        let oldFrame = window.frame
        let target = expanded ? expandedSize : collapsedSize
        // Anchor bottom-center so pet stays in place while panel expands upward
        let newX = oldFrame.midX - target.width / 2.0
        let newY = oldFrame.minY
        let screen = window.screen?.visibleFrame ?? NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let clampedX = min(max(newX, screen.minX + 8), screen.maxX - target.width - 8)
        let clampedY = min(max(newY, screen.minY + 8), screen.maxY - target.height - 8)
        let newFrame = NSRect(x: clampedX, y: clampedY, width: target.width, height: target.height)
        window.setFrame(newFrame, display: true, animate: false)
    }

    // Auto-discover server URL & ingest token from existing LaunchAgents or pet_config.json
    func discoverCredentials() -> (baseUrl: String, token: String?) {
        let home = FileManager.default.homeDirectoryForCurrentUser
        // 1. Check ~/.tashan-quota/pet_config.json
        let cfgPath = home.appendingPathComponent(".tashan-quota/pet_config.json")
        if let data = try? Data(contentsOf: cfgPath),
           let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            let base = (obj["base_url"] as? String) ?? "https://preview.tashan.ac.cn/quota"
            let tok = obj["token"] as? String
            if let tok = tok, !tok.isEmpty {
                return (base.trimmingCharacters(in: CharacterSet(charactersIn: "/")), tok)
            }
        }
        // 2. Scan ~/Library/LaunchAgents/cn.ac.tashan.*.plist for --server and --token
        let laDir = home.appendingPathComponent("Library/LaunchAgents")
        if let items = try? FileManager.default.contentsOfDirectory(at: laDir, includingPropertiesForKeys: nil) {
            for item in items where item.lastPathComponent.hasPrefix("cn.ac.tashan.") && item.pathExtension == "plist" {
                if let plistData = try? Data(contentsOf: item),
                   let plist = try? PropertyListSerialization.propertyList(from: plistData, format: nil) as? [String: Any],
                   let args = plist["ProgramArguments"] as? [String] {
                    var server: String?
                    var token: String?
                    for i in 0..<args.count {
                        if args[i] == "--server", i + 1 < args.count { server = args[i + 1] }
                        if args[i] == "--token", i + 1 < args.count { token = args[i + 1] }
                    }
                    if let tok = token, !tok.isEmpty, tok != "dry-run",
                       let s = server, s.hasSuffix("/api/ingest") {
                        let base = String(s.dropLast("/api/ingest".count))
                        return (base, tok)
                    }
                }
            }
        }
        return ("https://preview.tashan.ac.cn/quota", nil)
    }

    func fetchAndPushData() {
        DispatchQueue.global(qos: .utility).async { [weak self] in
            guard let self = self else { return }
            let creds = self.discoverCredentials()
            if let tok = creds.token,
               let url = URL(string: "\(creds.baseUrl)/api/pet-summary") {
                var req = URLRequest(url: url, timeoutInterval: 8)
                req.setValue("Bearer \(tok)", forHTTPHeaderField: "Authorization")
                let sem = DispatchSemaphore(value: 0)
                var fetchedJSON: String?
                URLSession.shared.dataTask(with: req) { data, resp, _ in
                    if let http = resp as? HTTPURLResponse, http.statusCode == 200,
                       let data = data, let txt = String(data: data, encoding: .utf8) {
                        fetchedJSON = txt
                    }
                    sem.signal()
                }.resume()
                sem.wait()
                if let json = fetchedJSON {
                    self.applyCloudVisibilityIfChanged(jsonString: json)
                    DispatchQueue.main.async {
                        self.webView.evaluateJavaScript("window.onPetData && window.onPetData(\(json));", completionHandler: nil)
                    }
                    return
                }
            }
            // Fallback: run local agent.py --dry-run
            if let fallbackJSON = self.runLocalFallback() {
                DispatchQueue.main.async {
                    self.webView.evaluateJavaScript("window.onPetData && window.onPetData(\(fallbackJSON));", completionHandler: nil)
                }
            }
        }
    }

    func applyCloudVisibilityIfChanged(jsonString: String) {
        guard let data = jsonString.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let prefs = obj["pet_prefs"] as? [String: Any] else { return }
        let ts = (prefs["updated_at"] as? String) ?? ""
        if !ts.isEmpty && ts != lastCloudPrefsTs {
            lastCloudPrefsTs = ts
            if let vis = prefs["visible"] as? Bool {
                DispatchQueue.main.async {
                    if vis {
                        self.window.orderFrontRegardless()
                    } else {
                        self.window.orderOut(nil)
                    }
                }
            }
        }
    }

    func pushPrefsToCloud(_ payload: [String: Any]) {
        guard !payload.isEmpty else { return }
        DispatchQueue.global(qos: .utility).async { [weak self] in
            guard let self = self else { return }
            let creds = self.discoverCredentials()
            guard let tok = creds.token,
                  let url = URL(string: "\(creds.baseUrl)/api/my/pet-prefs"),
                  let body = try? JSONSerialization.data(withJSONObject: payload) else { return }
            var req = URLRequest(url: url, timeoutInterval: 8)
            req.httpMethod = "POST"
            req.setValue("Bearer \(tok)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = body
            URLSession.shared.dataTask(with: req) { data, _, _ in
                if let data = data,
                   let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                   let prefs = obj["pet_prefs"] as? [String: Any],
                   let ts = prefs["updated_at"] as? String {
                    self.lastCloudPrefsTs = ts
                }
            }.resume()
        }
    }

    func markMessageRead(id: String) {
        DispatchQueue.global(qos: .utility).async { [weak self] in
            guard let self = self else { return }
            let creds = self.discoverCredentials()
            guard let tok = creds.token,
                  let url = URL(string: "\(creds.baseUrl)/api/messages/read"),
                  let body = try? JSONSerialization.data(withJSONObject: ["id": id]) else { return }
            var req = URLRequest(url: url, timeoutInterval: 8)
            req.httpMethod = "POST"
            req.setValue("Bearer \(tok)", forHTTPHeaderField: "Authorization")
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = body
            URLSession.shared.dataTask(with: req) { _, _, _ in
                self.fetchAndPushData()
            }.resume()
        }
    }

    // Lightweight loopback HTTP bridge on 127.0.0.1:18799 for instant web-to-pet wake/sync
    // Enforces Host + configured Origin whitelist + Private Network Access preflight.
    func startLocalControlServer() {
        guard let port = NWEndpoint.Port(rawValue: 18799) else { return }
        let params = NWParameters.tcp
        params.requiredLocalEndpoint = NWEndpoint.hostPort(host: .ipv4(.loopback), port: port)
        guard let listener = try? NWListener(using: params) else { return }
        listener.newConnectionHandler = { [weak self] conn in
            conn.start(queue: .global(qos: .utility))
            conn.receive(minimumIncompleteLength: 1, maximumLength: 4096) { data, _, _, _ in
                let reqStr = data.flatMap { String(data: $0, encoding: .utf8) } ?? ""
                let lines = reqStr.components(separatedBy: "\r\n")
                let firstLine = lines.first ?? ""
                let parts = firstLine.split(separator: " ")
                let method = parts.count >= 1 ? String(parts[0]) : ""
                let path = parts.count >= 2 ? String(parts[1]) : "/"

                var headers: [String: String] = [:]
                for line in lines.dropFirst() {
                    if line.isEmpty { break }
                    if let idx = line.firstIndex(of: ":") {
                        let k = line[..<idx].trimmingCharacters(in: .whitespaces).lowercased()
                        let v = line[line.index(after: idx)...].trimmingCharacters(in: .whitespaces)
                        headers[k] = v
                    }
                }

                let hostOk = (headers["host"] == "127.0.0.1:18799")
                let origin = headers["origin"] ?? ""
                var allowedOrigins: Set<String> = ["https://preview.tashan.ac.cn"]
                if let baseStr = self?.discoverCredentials().baseUrl, let u = URL(string: baseStr),
                   let scheme = u.scheme, let h = u.host {
                    let portPart = u.port.map { ":\($0)" } ?? ""
                    allowedOrigins.insert("\(scheme)://\(h)\(portPart)")
                }
                let originOk = allowedOrigins.contains(origin) || origin.hasPrefix("http://127.0.0.1:") || origin.hasPrefix("http://localhost:")
                let pathOk = (path == "/show" || path == "/hide" || path == "/sync")

                let resp: String
                if !hostOk || !originOk || !pathOk {
                    resp = "HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                } else if method == "OPTIONS" {
                    resp = "HTTP/1.1 204 No Content\r\nAccess-Control-Allow-Origin: \(origin)\r\nAccess-Control-Allow-Private-Network: true\r\nAccess-Control-Allow-Methods: GET, POST, OPTIONS\r\nVary: Origin\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                } else if method == "GET" || method == "POST" {
                    DispatchQueue.main.async {
                        if path == "/show" {
                            self?.window.orderFrontRegardless()
                            self?.fetchAndPushData()
                        } else if path == "/hide" {
                            self?.window.orderOut(nil)
                        } else if path == "/sync" {
                            self?.fetchAndPushData()
                        }
                    }
                    let body = "{\"ok\":true}"
                    resp = "HTTP/1.1 200 OK\r\nAccess-Control-Allow-Origin: \(origin)\r\nAccess-Control-Allow-Private-Network: true\r\nAccess-Control-Allow-Methods: GET, POST, OPTIONS\r\nVary: Origin\r\nCache-Control: no-store\r\nContent-Type: application/json\r\nContent-Length: \(body.utf8.count)\r\nConnection: close\r\n\r\n\(body)"
                } else {
                    resp = "HTTP/1.1 405 Method Not Allowed\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                }
                conn.send(content: resp.data(using: .utf8), completion: .contentProcessed { _ in
                    conn.cancel()
                })
            }
        }
        listener.start(queue: .global(qos: .utility))
        self.localListener = listener
    }

    func runLocalFallback() -> String? {
        let petDir = resolvePetDir()
        let agentPath = petDir.deletingLastPathComponent().appendingPathComponent("agent.py").path
        guard FileManager.default.fileExists(atPath: agentPath) else { return nil }
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        proc.arguments = [agentPath, "--server", "http://127.0.0.1", "--token", "dry-run", "--dry-run"]
        let pipe = Pipe()
        proc.standardOutput = pipe
        proc.standardError = FileHandle.nullDevice
        do {
            try proc.run()
            proc.waitUntilExit()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let byDay = obj["by_day"] as? [String: [String: Any]] else { return nil }
            let df = DateFormatter()
            df.dateFormat = "yyyy-MM-dd"
            let todayKey = df.string(from: Date())
            let td = byDay[todayKey] ?? [:]
            let payload: [String: Any] = [
                "dashboard_url": "https://preview.tashan.ac.cn/quota/",
                "member": [
                    "display_name": "本机",
                    "today_input": td["input"] ?? 0,
                    "today_output": td["output"] ?? 0,
                    "today_cache": td["cache_read"] ?? 0,
                    "today_calls": td["calls"] ?? 0,
                    "last_seen_sec_ago": 0
                ],
                "team": [
                    "total_members": 0,
                    "active_members_20m": 0,
                    "today_total_tokens": ((td["input"] as? Int) ?? 0) + ((td["output"] as? Int) ?? 0),
                    "active_list": []
                ]
            ]
            if let out = try? JSONSerialization.data(withJSONObject: payload),
               let str = String(data: out, encoding: .utf8) {
                return str
            }
        } catch {}
        return nil
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.run()
