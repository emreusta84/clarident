import Foundation
import Observation

@MainActor
@Observable
final class AuthViewModel {
    enum Mode: String, CaseIterable, Identifiable {
        case login = "Giriş yap"
        case register = "Kayıt ol"

        var id: String { rawValue }
    }

    var mode: Mode = .login
    var role: UserRole = .patient
    var fullName = ""
    var email = ""
    var password = ""
    private(set) var isSubmitting = false
    private(set) var errorMessage: String?

    var validationMessage: String? {
        let trimmedEmail = email.trimmingCharacters(in: .whitespaces)
        if !trimmedEmail.contains("@") || !trimmedEmail.contains(".") {
            return "Geçerli bir e-posta adresi girin."
        }
        if mode == .register {
            if fullName.trimmingCharacters(in: .whitespaces).count < 2 {
                return "Adınızı ve soyadınızı girin."
            }
            if password.count < 8 {
                return "Şifre en az 8 karakter olmalı."
            }
        } else if password.isEmpty {
            return "Şifrenizi girin."
        }
        return nil
    }

    var canSubmit: Bool { validationMessage == nil && !isSubmitting }

    func fillDemo(role: UserRole) {
        mode = .login
        email = role == .patient ? "hasta@clarident.app" : "klinik01@clarident.app"
        password = "Demo1234!"
        errorMessage = nil
    }

    func submit(using session: SessionStore) async {
        guard canSubmit else {
            errorMessage = validationMessage
            return
        }
        isSubmitting = true
        errorMessage = nil
        defer { isSubmitting = false }

        let email = email.trimmingCharacters(in: .whitespaces).lowercased()
        do {
            switch mode {
            case .login:
                try await session.login(email: email, password: password)
            case .register:
                try await session.register(
                    Registration(
                        email: email,
                        password: password,
                        fullName: fullName.trimmingCharacters(in: .whitespaces),
                        role: role
                    )
                )
            }
        } catch {
            errorMessage = error.userMessage
        }
    }
}
