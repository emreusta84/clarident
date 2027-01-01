import Foundation

enum APIError: Error, Equatable, LocalizedError {
    /// The server answered with its `{"detail": {"code", "message"}}` envelope.
    case server(status: Int, code: String, message: String)
    case sessionExpired
    case offline
    case invalidResponse

    var code: String? {
        if case let .server(_, code, _) = self { return code }
        return nil
    }

    var errorDescription: String? {
        switch self {
        case let .server(_, _, message): message
        case .sessionExpired: "Oturumunuzun süresi doldu. Lütfen yeniden giriş yapın."
        case .offline: "Sunucuya ulaşılamadı. Bağlantınızı kontrol edip yeniden deneyin."
        case .invalidResponse: "Sunucudan beklenmeyen bir yanıt alındı."
        }
    }
}

struct ErrorEnvelope: Decodable {
    struct Detail: Decodable {
        let code: String
        let message: String
    }

    let detail: Detail
}

extension Error {
    var userMessage: String {
        (self as? LocalizedError)?.errorDescription ?? "Beklenmeyen bir hata oluştu."
    }
}
