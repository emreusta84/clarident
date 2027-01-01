import Foundation
import Observation

@MainActor
@Observable
final class LeadsViewModel {
    private(set) var leads: [Consultation] = []
    private(set) var isLoading = true
    private(set) var errorMessage: String?
    var filter: ConsultationStatus?

    private let api: ClaridentAPI

    init(api: ClaridentAPI) {
        self.api = api
    }

    var visibleLeads: [Consultation] {
        guard let filter else { return leads.filter { $0.status != .archived } }
        return leads.filter { $0.status == filter }
    }

    func count(for status: ConsultationStatus) -> Int {
        leads.filter { $0.status == status }.count
    }

    func load() async {
        do {
            leads = try await api.consultations()
            errorMessage = nil
        } catch is CancellationError {
            return
        } catch {
            errorMessage = error.userMessage
        }
        isLoading = false
    }

    /// Applies the new status immediately and rolls back if the server rejects it.
    func setStatus(_ status: ConsultationStatus, for lead: Consultation) async {
        guard let index = leads.firstIndex(where: { $0.id == lead.id }) else { return }
        let previous = leads[index].status
        guard previous != status else { return }
        leads[index].status = status
        errorMessage = nil
        do {
            let updated = try await api.updateConsultation(id: lead.id, status: status)
            if let current = leads.firstIndex(where: { $0.id == lead.id }) {
                leads[current] = updated
            }
        } catch {
            if let current = leads.firstIndex(where: { $0.id == lead.id }) {
                leads[current].status = previous
            }
            errorMessage = error.userMessage
        }
    }
}
