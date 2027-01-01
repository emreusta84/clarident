import SwiftUI

struct LeadsView: View {
    @Environment(SessionStore.self) private var session
    @State private var model: LeadsViewModel?

    var body: some View {
        NavigationStack {
            Group {
                if let model {
                    list(model)
                } else {
                    ProgressView()
                }
            }
            .navigationTitle("Hasta talepleri")
            .background(Theme.background)
        }
        .task {
            if model == nil {
                let created = LeadsViewModel(api: session.api)
                model = created
                await created.load()
            }
        }
    }

    private func list(_ model: LeadsViewModel) -> some View {
        @Bindable var model = model
        return ScrollView {
            LazyVStack(spacing: 12) {
                Picker("Durum", selection: $model.filter) {
                    Text("Açık").tag(ConsultationStatus?.none)
                    ForEach(ConsultationStatus.allCases) { status in
                        Text("\(status.title) (\(model.count(for: status)))")
                            .tag(ConsultationStatus?.some(status))
                    }
                }
                .pickerStyle(.menu)
                .frame(maxWidth: .infinity, alignment: .leading)

                if let message = model.errorMessage {
                    ErrorBanner(message: message)
                }
                ForEach(model.visibleLeads) { lead in
                    NavigationLink {
                        LeadDetailView(leadID: lead.id, model: model)
                    } label: {
                        LeadCard(lead: lead)
                    }
                    .buttonStyle(.plain)
                }
                if !model.isLoading, model.visibleLeads.isEmpty, model.errorMessage == nil {
                    ContentUnavailableView(
                        "Bu listede talep yok",
                        systemImage: "tray",
                        description: Text("Hastalar raporlarını gönderdiğinde burada görünür.")
                    )
                }
            }
            .padding(16)
        }
        .overlay { if model.isLoading { ProgressView() } }
        .refreshable { await model.load() }
    }
}

struct LeadCard: View {
    let lead: Consultation

    var body: some View {
        Card {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(lead.patient.fullName).font(.headline)
                    Text(patientLine).font(.caption).foregroundStyle(.secondary)
                }
                Spacer()
                MatchBadge(percent: lead.matchPercent)
            }
            Text(lead.report.findings.joined(separator: " · "))
                .font(.subheadline)
                .lineLimit(2)
            HStack {
                Chip(text: lead.status.title, tint: lead.status.tint)
                Chip(text: lead.budgetAlignment.title, tint: lead.budgetAlignment.tint)
                Spacer()
                Text(Formatters.priceRange(lead.report.estimate.totalMin, lead.report.estimate.totalMax))
                    .font(.footnote.monospacedDigit())
                    .foregroundStyle(.secondary)
            }
        }
        .accessibilityElement(children: .combine)
    }

    private var patientLine: String {
        [lead.patient.age.map { "\($0) yaş" }, lead.patient.city, Formatters.date(lead.createdAt)]
            .compactMap { $0 }
            .joined(separator: " · ")
    }
}

struct LeadDetailView: View {
    let leadID: UUID
    let model: LeadsViewModel

    var body: some View {
        ScrollView {
            if let lead = model.leads.first(where: { $0.id == leadID }) {
                VStack(alignment: .leading, spacing: 16) {
                    statusCard(lead)
                    patientCard(lead)
                    reportCard(lead)
                    DisclaimerView(
                        text: "Bulgular yapay zekâ destekli ön değerlendirmedir; klinik muayene ile doğrulanmalıdır."
                    )
                }
                .padding(16)
            }
        }
        .background(Theme.background)
        .navigationTitle("Talep detayı")
        .navigationBarTitleDisplayMode(.inline)
    }

    private func statusCard(_ lead: Consultation) -> some View {
        Card {
            Text("Durum").font(.headline)
            // A segmented control truncates "Randevu verildi" on standard-width phones.
            LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 8) {
                ForEach(ConsultationStatus.allCases) { status in
                    let isSelected = lead.status == status
                    Button {
                        guard !isSelected else { return }
                        Task { await model.setStatus(status, for: lead) }
                    } label: {
                        Text(status.title)
                            .font(.subheadline.weight(.semibold))
                            .lineLimit(1)
                            .minimumScaleFactor(0.8)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 10)
                            .foregroundStyle(isSelected ? Color.white : Theme.brand)
                            .background(
                                isSelected ? Theme.brand : Theme.brand.opacity(0.12),
                                in: RoundedRectangle(cornerRadius: 10)
                            )
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(isSelected ? .isSelected : [])
                }
            }
            if let message = model.errorMessage {
                ErrorBanner(message: message)
            }
        }
    }

    private func patientCard(_ lead: Consultation) -> some View {
        Card {
            Text(lead.patient.fullName).font(.headline)
            LabeledContent("Yaş", value: lead.patient.age.map(String.init) ?? "Belirtilmedi")
            LabeledContent("Şehir", value: lead.patient.city ?? "Belirtilmedi")
            LabeledContent("Bütçe", value: "\(lead.patient.budgetTier.title) · \(lead.budgetAlignment.title)")
            LabeledContent("Kaygı düzeyi", value: "\(lead.patient.anxietyLevel)/5")
            if !lead.patient.allergies.isEmpty {
                LabeledContent("Alerjiler", value: lead.patient.allergies.joined(separator: ", "))
            }
            if !lead.message.isEmpty {
                Divider()
                Text("Hastanın notu").font(.subheadline.weight(.semibold))
                Text(lead.message).font(.subheadline)
            }
        }
        .font(.subheadline)
    }

    private func reportCard(_ lead: Consultation) -> some View {
        Card {
            HStack {
                Text("Ön değerlendirme").font(.headline)
                Spacer()
                ConfidenceBadge(value: lead.report.confidenceScore)
            }
            if !lead.report.complaint.isEmpty {
                Text("“\(lead.report.complaint)”").font(.subheadline).foregroundStyle(.secondary)
            }
            ForEach(lead.report.findings, id: \.self) { finding in
                Label(finding, systemImage: "circle.fill")
                    .font(.subheadline)
                    .labelStyle(.titleAndIcon)
                    .imageScale(.small)
            }
            ChipFlow(items: lead.report.suggestedCategories.map(\.title))
            Divider()
            ForEach(lead.report.estimate.items) { item in
                HStack {
                    Text(item.quantity > 1 ? "\(item.name) × \(item.quantity)" : item.name)
                    Spacer()
                    Text(Formatters.priceRange(item.minTotal, item.maxTotal)).monospacedDigit()
                }
                .font(.footnote)
            }
            HStack {
                Text("Karmaşıklık: \(lead.report.complexityLevel.title)")
                Spacer()
                Text(Formatters.priceRange(lead.report.estimate.totalMin, lead.report.estimate.totalMax))
                    .monospacedDigit()
            }
            .font(.subheadline.weight(.semibold))
        }
    }
}

extension ConsultationStatus {
    var tint: Color {
        switch self {
        case .new: .blue
        case .reviewed: .orange
        case .scheduled: .green
        case .archived: .gray
        }
    }
}

extension BudgetAlignment {
    var tint: Color {
        switch self {
        case .aligned: .green
        case .near: .orange
        case .mismatch: .red
        }
    }
}
