import Foundation

/// Composition root: the only place that knows about concrete implementations.
struct AppEnvironment {
    let api: ClaridentAPI
    let tokens: TokenStore

    static func live() -> AppEnvironment {
        let tokens = KeychainTokenStore()
        let configured = Bundle.main.object(forInfoDictionaryKey: "APIBaseURL") as? String
        let baseURL = configured.flatMap(URL.init(string:)) ?? URL(string: "http://localhost:8000")!
        let client = APIClient(baseURL: baseURL, tokens: tokens)
        return AppEnvironment(api: LiveClaridentAPI(client: client), tokens: tokens)
    }
}
