import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

/// Internal HTTP transport. Immutable, so it is shared across tasks without an actor: responses
/// decode in parallel instead of queueing behind one another.
final class HTTPClient: Sendable {
    let baseURL: URL
    let token: String
    let session: URLSession
    let decoder: JSONDecoder
    let encoder: JSONEncoder

    init(baseURL: URL, token: String, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.token = token
        self.session = session
        let dec = JSONDecoder()
        // The API returns ISO8601 strings; we keep `created_at` etc. as strings to
        // mirror the Python SDK 1:1, but the decoder is configured for any future
        // `Date` properties.
        dec.dateDecodingStrategy = .iso8601
        self.decoder = dec
        let enc = JSONEncoder()
        enc.dateEncodingStrategy = .iso8601
        self.encoder = enc
    }

    // MARK: - URL building

    /// RFC 3986 unreserved characters. `.urlQueryAllowed` lets `+`, `&` and `=`
    /// through, so an email like `a+b@x.io` would reach the server as `a b@x.io`.
    private static let queryValueAllowed = CharacterSet(
        charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")

    func url(path: String, query: [URLQueryItem] = [], stripEmpty: Bool = true) -> URL {
        // Preserve trailing slashes by hand-building the string — URLComponents
        // will silently strip them when round-tripping `path`.
        var base = baseURL.absoluteString
        if base.hasSuffix("/") { base.removeLast() }
        var combined = base + path
        let filtered = query.filter { $0.value != nil && (!stripEmpty || $0.value != "") }
        if !filtered.isEmpty {
            var qs: [String] = []
            for item in filtered {
                let k = item.name.addingPercentEncoding(withAllowedCharacters: Self.queryValueAllowed) ?? item.name
                let v = (item.value ?? "").addingPercentEncoding(withAllowedCharacters: Self.queryValueAllowed) ?? ""
                qs.append("\(k)=\(v)")
            }
            combined += "?" + qs.joined(separator: "&")
        }
        return URL(string: combined) ?? baseURL
    }

    func makeRequest(_ method: String, _ url: URL) -> URLRequest {
        var req = URLRequest(url: url)
        req.httpMethod = method
        // Empty token: the unauthenticated sign-in calls (``MechbaseAuth``).
        if !token.isEmpty { req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        req.setValue("mechbase-swift/0.4", forHTTPHeaderField: "User-Agent")
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        // The server's day windows ("today", the 7-day strip) follow the caller's zone.
        req.setValue(TimeZone.current.identifier, forHTTPHeaderField: "X-Timezone")
        return req
    }

    // MARK: - Verbs

    func get<T: Decodable>(_ path: String, query: [URLQueryItem] = [], stripEmpty: Bool = true, as: T.Type) async throws -> T {
        let req = makeRequest("GET", url(path: path, query: query, stripEmpty: stripEmpty))
        return try await send(req)
    }

    /// GET a non-JSON body (a file download) as raw bytes.
    func getData(_ path: String, query: [URLQueryItem] = []) async throws -> Data {
        var req = makeRequest("GET", url(path: path, query: query))
        req.setValue("*/*", forHTTPHeaderField: "Accept")
        let raw: RawData = try await send(req)
        return raw.data
    }

    func post<T: Decodable>(_ path: String, headers: [String: String] = [:], as: T.Type) async throws -> T {
        var req = makeRequest("POST", url(path: path))
        for (k, v) in headers { req.setValue(v, forHTTPHeaderField: k) }
        return try await send(req)
    }

    func postJSON<T: Decodable, B: Encodable>(_ path: String, body: B, headers: [String: String] = [:], as: T.Type) async throws -> T {
        var req = makeRequest("POST", url(path: path))
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        for (k, v) in headers { req.setValue(v, forHTTPHeaderField: k) }
        req.httpBody = try encoder.encode(body)
        return try await send(req)
    }

    /// `postJSON` that also hands back the status code, for creates that answer 201 or 200.
    func postJSONWithStatus<T: Decodable, B: Encodable>(_ path: String, body: B, as: T.Type) async throws -> (T, Int) {
        var req = makeRequest("POST", url(path: path))
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try encoder.encode(body)
        return try await sendWithStatus(req)
    }

    func putJSON<T: Decodable, B: Encodable>(_ path: String, body: B, as: T.Type) async throws -> T {
        var req = makeRequest("PUT", url(path: path))
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try encoder.encode(body)
        return try await send(req)
    }

    func patchJSON<T: Decodable, B: Encodable>(_ path: String, body: B, as: T.Type) async throws -> T {
        var req = makeRequest("PATCH", url(path: path))
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try encoder.encode(body)
        return try await send(req)
    }

    func delete<T: Decodable>(_ path: String, query: [URLQueryItem] = [], as: T.Type) async throws -> T {
        let req = makeRequest("DELETE", url(path: path, query: query))
        return try await send(req)
    }

    func postMultipart<T: Decodable>(
        _ path: String,
        fields: [String: String],
        files: [(name: String, filename: String, mimeType: String, data: Data)],
        headers: [String: String] = [:],
        as: T.Type
    ) async throws -> T {
        let boundary = "----MechbaseSwiftBoundary\(UUID().uuidString)"
        var req = makeRequest("POST", url(path: path))
        req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        // An upload on a slow link, and the server working on the file after it, go quiet for longer
        // than a read does: don't give up on it after the session's short idle timeout.
        req.timeoutInterval = max(req.timeoutInterval, 120)
        for (k, v) in headers { req.setValue(v, forHTTPHeaderField: k) }
        req.httpBody = Self.buildMultipart(boundary: boundary, fields: fields, files: files)
        return try await send(req)
    }

    static func buildMultipart(
        boundary: String,
        fields: [String: String],
        files: [(name: String, filename: String, mimeType: String, data: Data)]
    ) -> Data {
        var body = Data()
        let crlf = "\r\n"
        for (k, v) in fields {
            body.append("--\(boundary)\(crlf)".data(using: .utf8)!)
            body.append("Content-Disposition: form-data; name=\"\(k)\"\(crlf)\(crlf)".data(using: .utf8)!)
            body.append(v.data(using: .utf8)!)
            body.append(crlf.data(using: .utf8)!)
        }
        for f in files {
            body.append("--\(boundary)\(crlf)".data(using: .utf8)!)
            body.append("Content-Disposition: form-data; name=\"\(f.name)\"; filename=\"\(f.filename)\"\(crlf)".data(using: .utf8)!)
            body.append("Content-Type: \(f.mimeType)\(crlf)\(crlf)".data(using: .utf8)!)
            body.append(f.data)
            body.append(crlf.data(using: .utf8)!)
        }
        body.append("--\(boundary)--\(crlf)".data(using: .utf8)!)
        return body
    }

    // MARK: - Send + decode

    /// Delays before a GET is tried again after a 502/503/504 (a deploy or proxy blip).
    static let gatewayRetryDelays: [Duration] = [.milliseconds(500), .milliseconds(1500)]

    private func send<T: Decodable>(_ req: URLRequest) async throws -> T {
        try await sendWithStatus(req).0
    }

    private func sendWithStatus<T: Decodable>(_ req: URLRequest) async throws -> (T, Int) {
        var attempt = 0
        while true {
            let data: Data
            let response: URLResponse
            do {
                (data, response) = try await session.data(for: req)
            } catch {
                throw MechbaseError.transport(error)
            }
            guard let http = response as? HTTPURLResponse else {
                throw MechbaseError.server(0, "no http response")
            }
            let status = http.statusCode
            if (200..<300).contains(status) {
                if T.self == RawData.self {
                    // swiftlint:disable:next force_cast
                    return (RawData(data: data) as! T, status)
                }
                if T.self == EmptyResponse.self {
                    // swiftlint:disable:next force_cast
                    return (EmptyResponse() as! T, status)
                }
                do {
                    return (try decoder.decode(T.self, from: data), status)
                } catch {
                    throw MechbaseError.transport(error)
                }
            }
            // Only a GET is safe to repeat: a write may have reached the server.
            if req.httpMethod == "GET", [502, 503, 504].contains(status), attempt < Self.gatewayRetryDelays.count {
                try await Task.sleep(for: Self.gatewayRetryDelays[attempt])
                attempt += 1
                continue
            }
            throw Self.mapError(status: status, data: data, retryAfter: http.value(forHTTPHeaderField: "Retry-After"))
        }
    }

    /// The SDK error for a non-2xx response.
    static func mapError(status: Int, data: Data, retryAfter: String? = nil) -> MechbaseError {
        let detail = Self.extractDetail(data) ?? ""
        let message = "\(status) \(detail)"
        switch status {
        case 401, 403: return .auth(message)
        case 404: return .notFound(message)
        case 409: return .conflict(message, body: data)
        case 413: return .tooLarge(message)
        case 422: return .validation(message)
        // Only a sane wait: a proxy's `inf` or `1e30` would trap an app that rounds it to an Int.
        case 429: return .rateLimited(message, retryAfter: retryAfter.flatMap(TimeInterval.init).flatMap { (0...86_400).contains($0) ? $0 : nil })
        default: return .server(status, message)
        }
    }

    private static func extractDetail(_ data: Data) -> String? {
        guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            return String(data: data, encoding: .utf8)
        }
        let detail = obj["detail"] ?? obj["error"]
        // The API's own request validation answers a list: [{"loc": ["body", "payload", "name"], "msg": "…"}].
        if let items = detail as? [[String: Any]] {
            return items.compactMap { item in
                guard let msg = item["msg"] as? String else { return nil }
                let field = (item["loc"] as? [Any])?.last.map { "\($0): " } ?? ""
                return field + msg
            }.joined(separator: "; ")
        }
        return detail as? String
    }
}

/// Sentinel for endpoints that return 204 / nothing useful.
struct EmptyResponse: Decodable { init() {} }

/// Sentinel: hand back the response body undecoded.
struct RawData: Decodable { let data: Data; init(data: Data) { self.data = data }; init(from decoder: Decoder) throws { data = Data() } }
