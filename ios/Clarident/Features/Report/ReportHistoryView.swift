import SwiftUI

struct ReportHistoryView: View {
    @Environment(SessionStore.self) private var session
    @State private var reports: [Report] = []
    @State private var isLoading = true
    @State private var errorMessage: String?

    var body: some View {
        NavigationStack {
            List {
                if let errorMessage {
                    ErrorBanner(message: errorMessage)
                }
                ForEach(reports) { report in
                    NavigationLink(value: report) {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(report.observations.map(\.label).prefix(2).joined(separator: ", "))
                                .font(.subheadline.weight(.semibold))
                            Text(Formatters.priceRange(report.estimate.totalMin, report.estimate.totalMax))
                                .font(.subheadline.monospacedDigit())
                            Text(Formatters.date(report.createdAt))
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                    }
                }
            }
            .overlay {
                if isLoading {
                    ProgressView()
                } else if reports.isEmpty, errorMessage == nil {
                    ContentUnavailableView(
                        "Henüz rapor yok",
                        systemImage: "doc.text.magnifyingglass",
                        description: Text("Değerlendirme sekmesinden ilk raporunuzu oluşturun.")
                    )
                }
            }
            .navigationTitle("Raporlarım")
            .navigationDestination(for: Report.self) { ReportView(report: $0) }
            .refreshable { await load() }
            .task { await load() }
        }
    }

    private func load() async {
        do {
            reports = try await session.api.reports()
            errorMessage = nil
        } catch is CancellationError {
            return
        } catch {
            errorMessage = error.userMessage
        }
        isLoading = false
    }
}
