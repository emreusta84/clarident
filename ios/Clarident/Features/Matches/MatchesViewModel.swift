import Foundation
import Observation

@MainActor
@Observable
final class MatchesViewModel {
    private(set) var matches: [ClinicMatch] = []
    private(set) var requestedClinicIDs: Set<UUID> = []
    private(set) var isLoading = true
    private(set) var isRequesting = false
    private(set) var errorMessage: String?

    let report: Report
    private let api: ClaridentAPI

    init(report: Report, api: ClaridentAPI) {
        self.report = report
        self.api = api
    }

    func load() async {
        errorMessage = nil
        do {
            async let matches = api.matches(reportID: report.id)
            async let consultations = api.consultations()
            let (ranked, existing) = try await (matches, consultations)
            self.matches = ranked
            requestedClinicIDs = Set(
                existing.filter { $0.report.id == report.id }.map(\.clinic.id)
            )
        } catch is CancellationError {
            return
        } catch {
            errorMessage = error.userMessage
        }
        isLoading = false
    }

    func hasRequested(_ match: ClinicMatch) -> Bool {
        requestedClinicIDs.contains(match.clinic.id)
    }

    /// Returns `true` once the clinic has the request, including when it already had one.
    @discardableResult
    func requestConsultation(with match: ClinicMatch, message: String) async -> Bool {
        isRequesting = true
        errorMessage = nil
        defer { isRequesting = false }
        do {
            _ = try await api.requestConsultation(
                reportID: report.id,
                clinicID: match.clinic.id,
                message: message.trimmingCharacters(in: .whitespacesAndNewlines)
            )
            requestedClinicIDs.insert(match.clinic.id)
            return true
        } catch let error as APIError where error.code == "already_requested" {
            requestedClinicIDs.insert(match.clinic.id)
            return true
        } catch {
            errorMessage = error.userMessage
            return false
        }
    }
}
