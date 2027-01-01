import SwiftUI

struct ReportView: View {
    let report: Report

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                summary
                observations
                estimate
                limitations
                DisclaimerView(text: report.disclaimer)

                NavigationLink {
                    MatchesView(report: report)
                } label: {
                    Label("Size uygun klinikleri gör", systemImage: "person.2.fill")
                }
                .buttonStyle(PrimaryButtonStyle())
            }
            .padding(16)
        }
        .background(Theme.background)
        .navigationTitle("Ön değerlendirme raporu")
        .navigationBarTitleDisplayMode(.inline)
    }

    private var summary: some View {
        Card {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text(Formatters.date(report.createdAt))
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Text("Karmaşıklık: \(report.complexityLevel.title)")
                        .font(.headline)
                }
                Spacer()
                ConfidenceBadge(value: report.confidenceScore)
            }
            if !report.complaint.isEmpty {
                Text("“\(report.complaint)”")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
            ChipFlow(items: report.affectedRegions.map(\.title))
        }
    }

    private var observations: some View {
        Card {
            Text("Görünen bulgular").font(.headline)
            ForEach(report.observations) { observation in
                VStack(alignment: .leading, spacing: 4) {
                    HStack {
                        Text(observation.label).font(.subheadline.weight(.semibold))
                        Spacer()
                        Text("%\(Int((observation.confidence * 100).rounded()))")
                            .font(.caption.monospacedDigit())
                            .foregroundStyle(.secondary)
                    }
                    Text(observation.description)
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                    ProgressView(value: observation.confidence)
                }
                .accessibilityElement(children: .combine)
            }
        }
    }

    private var estimate: some View {
        Card {
            Text("Tahmini işlemler ve maliyet").font(.headline)
            ForEach(report.estimate.items) { item in
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.quantity > 1 ? "\(item.name) × \(item.quantity)" : item.name)
                            .font(.subheadline)
                        Text(item.category.title)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    Text(Formatters.priceRange(item.minTotal, item.maxTotal))
                        .font(.subheadline.monospacedDigit())
                        .multilineTextAlignment(.trailing)
                }
            }
            Divider()
            HStack {
                Text("Toplam").font(.headline)
                Spacer()
                Text(Formatters.priceRange(report.estimate.totalMin, report.estimate.totalMax))
                    .font(.headline.monospacedDigit())
                    .foregroundStyle(Theme.brandDark)
            }
            HStack(spacing: 16) {
                Label(
                    Formatters.range(report.estimate.visitsMin, report.estimate.visitsMax, unit: "seans"),
                    systemImage: "calendar"
                )
                if report.estimate.durationWeeksMax > 0 {
                    Label(
                        Formatters.range(
                            report.estimate.durationWeeksMin, report.estimate.durationWeeksMax, unit: "hafta"
                        ),
                        systemImage: "clock"
                    )
                }
            }
            .font(.footnote)
            .foregroundStyle(.secondary)
            Text("Fiyatlar \(report.estimate.tariffVersion) referans tarifesinden hesaplanır; yapay zekâ fiyat üretmez.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
    }

    @ViewBuilder private var limitations: some View {
        if !report.limitations.isEmpty {
            Card {
                Text("Fotoğraftan anlaşılamayanlar").font(.headline)
                ForEach(report.limitations, id: \.self) { limitation in
                    Label(limitation, systemImage: "eye.slash")
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                }
            }
        }
    }
}

struct ConfidenceBadge: View {
    let value: Double

    var body: some View {
        VStack(spacing: 2) {
            Text("%\(Int((value * 100).rounded()))")
                .font(.title3.bold().monospacedDigit())
            Text("güven").font(.caption2)
        }
        .foregroundStyle(Theme.brandDark)
        .padding(10)
        .background(Theme.brand.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
        .accessibilityElement(children: .combine)
    }
}
