import Foundation

// Foundation-only so the shared wire format can be tested without opening a window.
enum PetProtocol {
    static let home = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".tashan-quota")

    static func origin(_ base: String) -> String? {
        guard let parts = URLComponents(string: base),
              let host = parts.host?.lowercased(), !host.isEmpty, let scheme = parts.scheme?.lowercased(),
              parts.user == nil, parts.password == nil, parts.fragment == nil, parts.query == nil,
              scheme == "https" || (scheme == "http" && ["127.0.0.1", "localhost", "::1", "[::1]"].contains(host))
        else { return nil }
        let name = host == "::1" ? "[::1]" : host
        var result = "\(scheme)://\(name)"
        if let port = parts.port, port != (scheme == "https" ? 443 : 80) { result += ":\(port)" }
        return result
    }

    static func validate(_ header: String, origin: String?) -> (Int, String?) {
        let deny: (Int, String?) = (403, nil)
        guard let origin = origin, header.utf8.count <= 8192, header.hasSuffix("\r\n\r\n") else { return deny }
        let lines = header.components(separatedBy: "\r\n")
        let request = lines[0].components(separatedBy: " ")
        guard request.count == 3, request[2] == "HTTP/1.1",
              ["/show", "/hide", "/sync"].contains(request[1]) else { return deny }
        var headers = [String:String]()
        for line in lines.dropFirst().dropLast(2) {
            guard let split = line.firstIndex(of: ":"), split != line.startIndex else { return deny }
            let key = line[..<split].lowercased().trimmingCharacters(in: .whitespaces)
            guard headers[key] == nil else { return deny }
            headers[key] = String(line[line.index(after: split)...]).trimmingCharacters(in: .whitespaces)
        }
        guard headers["host"] == "127.0.0.1:18799", headers["origin"] == origin,
              headers["transfer-encoding"] == nil, headers["authorization"] == nil,
              (headers["content-length"] ?? "0") == "0" else { return deny }
        if request[0] == "OPTIONS", headers["access-control-request-method"] == "GET" { return (204, nil) }
        if request[0] == "GET" { return (200, request[1]) }
        return deny
    }

    static func offline(file: URL = home.appendingPathComponent("today_summary.json"), now: Date = Date()) -> [String: Any]? {
        let df = DateFormatter()
        df.locale = Locale(identifier: "en_US_POSIX")
        df.timeZone = TimeZone(secondsFromGMT: 8 * 3600)
        df.dateFormat = "yyyy-MM-dd"
        guard let size = try? file.resourceValues(forKeys: [.fileSizeKey]), (size.fileSize ?? 0) <= 16384,
              let data = try? Data(contentsOf: file), data.count <= 16384,
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              obj["version"] as? Int == 1, obj["date"] as? String == df.string(from: now),
              let member = obj["member"] as? [String: Int] else { return nil }
        return ["member": member]
    }
}

final class PetSessionDelegate: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil) // Keep device credentials on the configured server.
    }
}
