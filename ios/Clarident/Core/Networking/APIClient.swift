import Foundation

extension Notification.Name {
    static let sessionExpired = Notification.Name("app.clarident.sessionExpired")
}

/// Thin JSON client over `URLSession`: attaches the access token, maps the server error
/// envelope to `APIError`, and transparently refreshes an expired access token once.
actor APIClient {
    private let baseURL: URL
    private let session: URLSession
    private let tokens: TokenStore
    private var refreshTask: Task<TokenPair, Error>?

    static let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }()

    static let encoder: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.keyEncodingStrategy = .convertToSnakeCase
        return encoder
    }()

    init(baseURL: URL, session: URLSession = .shared, tokens: TokenStore) {
        self.baseURL = baseURL
        self.session = session
        self.tokens = tokens
    }

    func get<Response: Decodable>(_ path: String) async throws -> Response {
        try await send(request(path, method: "GET"))
    }

    func send<Body: Encodable, Response: Decodable>(
        _ method: String, _ path: String, body: Body, authorized: Bool = true
    ) async throws -> Response {
        var request = request(path, method: method)
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try Self.encoder.encode(body)
        return try await send(request, authorized: authorized)
    }

    func upload<Response: Decodable>(_ path: String, form: MultipartFormData) async throws -> Response {
        var request = request(path, method: "POST")
        request.setValue(form.contentType, forHTTPHeaderField: "Content-Type")
        request.httpBody = form.finalized()
        request.timeoutInterval = 90
        return try await send(request)
    }

    private func request(_ path: String, method: String) -> URLRequest {
        var request = URLRequest(url: baseURL.appending(path: "api/v1/\(path)"))
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        return request
    }

    private func send<Response: Decodable>(
        _ request: URLRequest, authorized: Bool = true
    ) async throws -> Response {
        var (data, response) = try await perform(request, authorized: authorized)

        if response.statusCode == 401, authorized, tokens.load() != nil {
            try await refreshTokens()
            (data, response) = try await perform(request, authorized: true)
            if response.statusCode == 401 {
                expireSession()
                throw APIError.sessionExpired
            }
        }

        guard (200..<300).contains(response.statusCode) else {
            if let envelope = try? Self.decoder.decode(ErrorEnvelope.self, from: data) {
                throw APIError.server(
                    status: response.statusCode,
                    code: envelope.detail.code,
                    message: envelope.detail.message
                )
            }
            throw APIError.invalidResponse
        }

        do {
            return try Self.decoder.decode(Response.self, from: data)
        } catch {
            throw APIError.invalidResponse
        }
    }

    private func perform(
        _ request: URLRequest, authorized: Bool
    ) async throws -> (Data, HTTPURLResponse) {
        var request = request
        if authorized, let access = tokens.load()?.accessToken {
            request.setValue("Bearer \(access)", forHTTPHeaderField: "Authorization")
        }
        do {
            let (data, response) = try await session.data(for: request)
            guard let http = response as? HTTPURLResponse else { throw APIError.invalidResponse }
            return (data, http)
        } catch let error as APIError {
            throw error
        } catch is CancellationError {
            throw CancellationError()
        } catch let error as URLError where error.code == .cancelled {
            throw CancellationError()
        } catch {
            throw APIError.offline
        }
    }

    /// Concurrent 401s share one refresh call so the refresh token is only spent once.
    private func refreshTokens() async throws {
        if let refreshTask {
            _ = try await refreshTask.value
            return
        }
        guard let refresh = tokens.load()?.refreshToken else { throw APIError.sessionExpired }

        let task = Task { () throws -> TokenPair in
            var request = self.request("auth/refresh", method: "POST")
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try Self.encoder.encode(["refresh_token": refresh])
            let (data, response) = try await self.perform(request, authorized: false)
            guard response.statusCode == 200 else { throw APIError.sessionExpired }
            return try Self.decoder.decode(TokenPair.self, from: data)
        }
        refreshTask = task
        defer { refreshTask = nil }

        do {
            tokens.save(try await task.value)
        } catch APIError.offline {
            throw APIError.offline
        } catch {
            expireSession()
            throw APIError.sessionExpired
        }
    }

    private func expireSession() {
        tokens.clear()
        Task { @MainActor in
            NotificationCenter.default.post(name: .sessionExpired, object: nil)
        }
    }
}
