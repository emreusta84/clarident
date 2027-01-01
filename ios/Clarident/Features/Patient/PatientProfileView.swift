import SwiftUI

struct PatientProfileView: View {
    let user: User
    @Environment(SessionStore.self) private var session
    @State private var model: PatientProfileViewModel?

    var body: some View {
        NavigationStack {
            Group {
                if let model {
                    form(model)
                } else {
                    ProgressView()
                }
            }
            .navigationTitle("Profil")
        }
        .task {
            if model == nil {
                let created = PatientProfileViewModel(api: session.api)
                model = created
                await created.load()
            }
        }
    }

    private func form(_ model: PatientProfileViewModel) -> some View {
        @Bindable var model = model
        return Form {
            Section("Hesap") {
                LabeledContent("Ad soyad", value: user.fullName)
                LabeledContent("E-posta", value: user.email)
            }

            Section {
                TextField("Yaş", text: $model.ageText)
                    .keyboardType(.numberPad)
                Picker("Şehir", selection: $model.profile.city) {
                    Text("Seçilmedi").tag(String?.none)
                    ForEach(model.cities, id: \.self) { Text($0).tag(String?.some($0)) }
                }
                Picker("Bütçe tercihi", selection: $model.profile.budgetTier) {
                    ForEach(BudgetTier.allCases) { Text($0.title).tag($0) }
                }
                Stepper(
                    "Diş hekimi kaygısı: \(model.profile.anxietyLevel)/5",
                    value: $model.profile.anxietyLevel, in: 1...5
                )
            } header: {
                Text("Eşleştirme tercihleri")
            } footer: {
                Text("Şehir ve bütçe, klinik sıralamasında %10 ağırlıkla kullanılır.")
            }

            Section("Sağlık bilgileri") {
                TextField("Diş geçmişi (ör. 2019'da kanal tedavisi)", text: $model.profile.dentalHistory, axis: .vertical)
                    .lineLimit(2...5)
                TextField("Alerjiler (virgülle ayırın)", text: $model.allergiesText)
            }

            if let message = model.errorMessage {
                Section { ErrorBanner(message: message) }
            }

            Section {
                Button {
                    Task { await model.save() }
                } label: {
                    HStack {
                        Text(model.isSaving ? "Kaydediliyor…" : "Kaydet")
                        if model.savedAt != nil, !model.isSaving {
                            Spacer()
                            Image(systemName: "checkmark.circle.fill").foregroundStyle(.green)
                        }
                    }
                }
                .disabled(model.isSaving || model.isLoading)

                Button("Çıkış yap", role: .destructive) { session.signOut() }
            }
        }
    }
}
