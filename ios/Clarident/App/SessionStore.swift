import Foundation
import Observation

@MainActor
@Observable
final class SessionStore {
    enum Phase: Equatable {
        case restoring
        case signedOut
        case signedIn(User)
    }

    private(set) var phase: Phase = .restoring
    var notice: String?

    let api: ClaridentAPI
    private let tokens: TokenStore
    private var expiryObserver: NSObjectProtocol?

    init(environment: AppEnvironment) {
        api = environment.api
        tokens = environment.tokens
        expiryObserver = NotificationCenter.default.addObserver(
            forName: .sessionExpired, object: nil, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in
                self?.phase = .signedOut
                self?.notice = APIError.sessionExpired.errorDescription
            }
        }
    }

    func restore() async {
        guard tokens.load() != nil else {
            phase = .signedOut
            return
        }
        do {
            phase = .signedIn(try await api.currentUser())
        } catch APIError.offline {
            phase = .signedOut
            notice = APIError.offline.errorDescription
        } catch {
            tokens.clear()
            phase = .signedOut
        }
    }

    func login(email: String, password: String) async throws {
        accept(try await api.login(email: email, password: password))
    }

    func register(_ registration: Registration) async throws {
        accept(try await api.register(registration))
    }

    func signOut() {
        tokens.clear()
        phase = .signedOut
    }

    private func accept(_ response: AuthResponse) {
        tokens.save(TokenPair(accessToken: response.accessToken, refreshToken: response.refreshToken))
        notice = nil
        phase = .signedIn(response.user)
    }
}
