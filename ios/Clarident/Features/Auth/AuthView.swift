import SwiftUI

struct AuthView: View {
    @Environment(SessionStore.self) private var session
    @State private var model = AuthViewModel()

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                header

                Picker("Mod", selection: $model.mode) {
                    ForEach(AuthViewModel.Mode.allCases) { Text($0.rawValue).tag($0) }
                }
                .pickerStyle(.segmented)

                Card {
                    if model.mode == .register {
                        Picker("Hesap türü", selection: $model.role) {
                            Text("Hastayım").tag(UserRole.patient)
                            Text("Diş hekimiyim").tag(UserRole.dentist)
                        }
                        .pickerStyle(.segmented)

                        TextField("Ad soyad", text: $model.fullName)
                            .textContentType(.name)
                        Divider()
                    }
                    TextField("E-posta", text: $model.email)
                        .textContentType(.emailAddress)
                        .keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    Divider()
                    SecureField("Şifre", text: $model.password)
                        .textContentType(model.mode == .login ? .password : .newPassword)
                }

                if let message = model.errorMessage ?? session.notice {
                    ErrorBanner(message: message)
                }

                Button {
                    Task { await model.submit(using: session) }
                } label: {
                    if model.isSubmitting {
                        ProgressView().tint(.white)
                    } else {
                        Text(model.mode.rawValue)
                    }
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(!model.canSubmit)

                demoAccounts
            }
            .padding(20)
        }
        .background(Theme.background)
    }

    private var header: some View {
        VStack(spacing: 8) {
            Image(systemName: "sparkles")
                .font(.system(size: 44))
                .foregroundStyle(Theme.brand)
            Text("Clarident")
                .font(.largeTitle.bold())
            Text("Yapay zekâ destekli ön değerlendirme ve size uygun diş hekimi eşleştirmesi")
                .font(.subheadline)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
        }
        .padding(.top, 32)
    }

    private var demoAccounts: some View {
        VStack(spacing: 10) {
            Text("Demo hesaplarıyla deneyin")
                .font(.footnote)
                .foregroundStyle(.secondary)
            HStack {
                Button("Demo hasta") { model.fillDemo(role: .patient) }
                Button("Demo diş hekimi") { model.fillDemo(role: .dentist) }
            }
            .buttonStyle(.bordered)
        }
        .padding(.top, 8)
    }
}
