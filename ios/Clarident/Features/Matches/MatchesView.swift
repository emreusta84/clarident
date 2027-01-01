import SwiftUI

struct MatchesView: View {
    let report: Report
    @Environment(SessionStore.self) private var session
    @State private var model: MatchesViewModel?
    @State private var selected: ClinicMatch?

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 12) {
                if let model {
                    if let message = model.errorMessage {
                        ErrorBanner(message: message)
                    }
                    ForEach(Array(model.matches.enumerated()), id: \.element.id) { index, match in
                        Button {
                            selected = match
                        } label: {
                            MatchCard(rank: index + 1, match: match, requested: model.hasRequested(match))
                        }
                        .buttonStyle(.plain)
                    }
                    if !model.isLoading, model.matches.isEmpty, model.errorMessage == nil {
                        ContentUnavailableView("Uygun klinik bulunamadı", systemImage: "person.2.slash")
                    }
                }
            }
            .padding(16)
        }
        .overlay {
            if model?.isLoading ?? true { ProgressView("Klinikler eşleştiriliyor…") }
        }
        .background(Theme.background)
        .navigationTitle("Size uygun klinikler")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            if model == nil {
                let created = MatchesViewModel(report: report, api: session.api)
                model = created
                await created.load()
            }
        }
        .sheet(item: $selected) { match in
            if let model {
                ClinicDetailSheet(match: match, model: model)
            }
        }
    }
}

struct MatchCard: View {
    let rank: Int
    let match: ClinicMatch
    let requested: Bool

    var body: some View {
        Card {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("\(rank). \(match.clinic.clinicName)").font(.headline)
                    Text("\(match.clinic.dentistName) · \(match.clinic.primarySpecialty.title)")
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                    Text(location)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                Spacer()
                MatchBadge(percent: match.matchPercent)
            }
            VStack(alignment: .leading, spacing: 4) {
                ForEach(match.reasons.prefix(3), id: \.self) { reason in
                    Label(reason, systemImage: "checkmark.circle.fill")
                        .font(.footnote)
                        .foregroundStyle(Theme.brandDark)
                }
            }
            if requested {
                Chip(text: "Görüşme talebi gönderildi", tint: .green)
            }
        }
        .accessibilityElement(children: .combine)
    }

    private var location: String {
        let place = "\(match.clinic.district), \(match.clinic.city)"
        guard let distance = match.distanceKm else { return place }
        return "\(place) · \(Int(distance.rounded())) km"
    }
}

struct MatchBadge: View {
    let percent: Int

    var body: some View {
        Text("%\(percent)")
            .font(.title3.bold().monospacedDigit())
            .foregroundStyle(.white)
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(Theme.brand, in: RoundedRectangle(cornerRadius: 10))
            .accessibilityLabel("Uyum yüzde \(percent)")
    }
}

struct ClinicDetailSheet: View {
    let match: ClinicMatch
    let model: MatchesViewModel
    @Environment(\.dismiss) private var dismiss
    @State private var message = ""

    private var clinic: Clinic { match.clinic }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Card {
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(clinic.dentistName).font(.headline)
                                Text("\(clinic.yearsExperience) yıl deneyim · \(clinic.priceTier.title)")
                                    .font(.subheadline)
                                    .foregroundStyle(.secondary)
                            }
                            Spacer()
                            MatchBadge(percent: match.matchPercent)
                        }
                        if !clinic.bio.isEmpty {
                            Text(clinic.bio).font(.subheadline)
                        }
                        ChipFlow(items: ([clinic.primarySpecialty] + clinic.subSpecialties).map(\.title))
                    }

                    Card {
                        Text("Neden bu klinik?").font(.headline)
                        ForEach(match.reasons, id: \.self) { reason in
                            Label(reason, systemImage: "checkmark.circle.fill").font(.subheadline)
                        }
                        Divider()
                        ScoreRow(title: "Vaka benzerliği", weight: 45, value: match.breakdown.semantic)
                        ScoreRow(title: "Uzmanlık ve işlem", weight: 30, value: match.breakdown.specialty)
                        ScoreRow(title: "Deneyim ve ekipman", weight: 15, value: match.breakdown.expertise)
                        ScoreRow(title: "Bütçe ve konum", weight: 10, value: match.breakdown.fit)
                    }

                    if !clinic.brands.isEmpty {
                        Card {
                            Text("Kullanılan markalar").font(.headline)
                            ChipFlow(items: clinic.brands, tint: .indigo)
                        }
                    }

                    requestSection
                }
                .padding(16)
            }
            .background(Theme.background)
            .navigationTitle(clinic.clinicName)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Kapat") { dismiss() }
                }
            }
        }
    }

    @ViewBuilder private var requestSection: some View {
        if model.hasRequested(match) {
            Label("Raporunuz bu kliniğe iletildi.", systemImage: "paperplane.fill")
                .font(.subheadline.weight(.medium))
                .foregroundStyle(.green)
                .frame(maxWidth: .infinity)
                .padding(14)
                .background(Color.green.opacity(0.12), in: RoundedRectangle(cornerRadius: 14))
        } else {
            Card {
                Text("Görüşme talebi").font(.headline)
                TextField("Hekime notunuz (isteğe bağlı)", text: $message, axis: .vertical)
                    .lineLimit(2...4)
                Text("Talep gönderdiğinizde ön değerlendirme raporunuz klinikle paylaşılır.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            if let error = model.errorMessage {
                ErrorBanner(message: error)
            }
            Button {
                Task { await model.requestConsultation(with: match, message: message) }
            } label: {
                if model.isRequesting {
                    ProgressView().tint(.white)
                } else {
                    Text("Görüşme talep et")
                }
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(model.isRequesting)
        }
    }
}

struct ScoreRow: View {
    let title: String
    let weight: Int
    let value: Double

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text("\(title) (%\(weight))").font(.caption)
                Spacer()
                Text("%\(Int((value * 100).rounded()))").font(.caption.monospacedDigit())
            }
            ProgressView(value: min(max(value, 0), 1))
        }
        .accessibilityElement(children: .combine)
    }
}
