import SwiftUI

struct ClinicProfileView: View {
    let user: User
    @Environment(SessionStore.self) private var session
    @State private var model: ClinicProfileViewModel?

    var body: some View {
        NavigationStack {
            Group {
                if let model, !model.isLoading {
                    form(model)
                } else {
                    ProgressView()
                }
            }
            .navigationTitle("Klinik profili")
        }
        .task {
            if model == nil {
                let created = ClinicProfileViewModel(api: session.api, dentistName: user.fullName)
                model = created
                await created.load()
            }
        }
    }

    private func form(_ model: ClinicProfileViewModel) -> some View {
        @Bindable var model = model
        return Form {
            if !model.hasClinic {
                Section {
                    Label(
                        "Hastalarla eşleşebilmek için klinik profilinizi tamamlayın.",
                        systemImage: "sparkles"
                    )
                    .font(.subheadline)
                }
            }

            Section("Hekim ve klinik") {
                TextField("Hekim adı", text: $model.draft.dentistName)
                TextField("Klinik adı", text: $model.draft.clinicName)
                TextField("Sicil no (TDB-34-01234)", text: $model.draft.licenseNumber)
                    .textInputAutocapitalization(.characters)
                    .autocorrectionDisabled()
                Picker("Şehir", selection: Binding(
                    get: { model.draft.city },
                    set: { model.selectCity($0) }
                )) {
                    Text("Seçin").tag("")
                    ForEach(model.catalog?.cityLocations ?? []) { Text($0.name).tag($0.name) }
                }
                TextField("İlçe", text: $model.draft.district)
            }

            Section("Uzmanlık") {
                Picker("Ana uzmanlık", selection: $model.draft.primarySpecialty) {
                    ForEach(Specialty.allCases) { Text($0.title).tag($0) }
                }
                Stepper("Deneyim: \(model.draft.yearsExperience) yıl", value: $model.draft.yearsExperience, in: 0...60)
                DisclosureGroup("Yan uzmanlıklar (\(model.draft.subSpecialties.count))") {
                    ForEach(Specialty.allCases.filter { $0 != model.draft.primarySpecialty }) { specialty in
                        SelectableRow(
                            title: specialty.title,
                            isSelected: model.draft.subSpecialties.contains(specialty)
                        ) { model.toggle(subSpecialty: specialty) }
                    }
                }
            }

            Section {
                DisclosureGroup("İşlemler (\(model.draft.procedures.count))") {
                    ForEach(model.catalog?.procedures ?? []) { procedure in
                        SelectableRow(
                            title: procedure.name,
                            subtitle: Formatters.priceRange(procedure.minPrice, procedure.maxPrice),
                            isSelected: model.offers(procedure)
                        ) { model.toggle(procedure) }
                    }
                }
                Picker("Fiyat bandı", selection: $model.draft.priceTier) {
                    ForEach(BudgetTier.allCases) { Text($0.title).tag($0) }
                }
            } header: {
                Text("İşlemler ve fiyat")
            } footer: {
                Text("Seçtiğiniz işlemler referans tarife aralığıyla eklenir.")
            }

            Section("Ekipman ve markalar") {
                ForEach(model.catalog?.equipmentOptions ?? []) { option in
                    SelectableRow(
                        title: option.label,
                        isSelected: model.draft.equipment.contains(option.code)
                    ) { model.toggle(equipment: option.code) }
                }
                TextField("Markalar (virgülle ayırın)", text: $model.brandsText)
            }

            Section("Hasta iletişimi") {
                TextField("Diller (ör. tr, en)", text: $model.languagesText)
                    .textInputAutocapitalization(.never)
                Toggle("Yurt dışından hasta kabul ediyorum", isOn: $model.draft.acceptsInternational)
                Stepper(
                    "Ortalama yanıt: \(model.draft.avgResponseHours) saat",
                    value: $model.draft.avgResponseHours, in: 1...168
                )
            }

            Section {
                TextField(
                    "Klinik yaklaşımınızı ve deneyiminizi anlatın", text: $model.draft.bio, axis: .vertical
                )
                .lineLimit(4...10)
            } header: {
                Text("Tanıtım")
            } footer: {
                Text("Bu metin, hasta raporlarıyla anlam benzerliği hesaplanırken kullanılır.")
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
                .disabled(model.isSaving)

                Button("Çıkış yap", role: .destructive) { session.signOut() }
            }
        }
    }
}

struct SelectableRow: View {
    let title: String
    var subtitle: String?
    let isSelected: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).foregroundStyle(.primary)
                    if let subtitle {
                        Text(subtitle).font(.caption).foregroundStyle(.secondary)
                    }
                }
                Spacer()
                Image(systemName: isSelected ? "checkmark.circle.fill" : "circle")
                    .foregroundStyle(isSelected ? Theme.brand : Color.secondary)
            }
        }
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }
}
