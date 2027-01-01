import Foundation
import Observation

@MainActor
@Observable
final class ClinicProfileViewModel {
    var draft = ClinicDraft()
    var brandsText = ""
    var languagesText = "tr"
    private(set) var catalog: Catalog?
    private(set) var hasClinic = false
    private(set) var isLoading = true
    private(set) var isSaving = false
    private(set) var savedAt: Date?
    private(set) var errorMessage: String?

    private let api: ClaridentAPI

    init(api: ClaridentAPI, dentistName: String) {
        self.api = api
        draft.dentistName = dentistName
    }

    static func isValidLicense(_ value: String) -> Bool {
        value.wholeMatch(of: #/TDB-\d{2}-\d{5}/#) != nil
    }

    var validationMessage: String? {
        if draft.clinicName.trimmingCharacters(in: .whitespaces).count < 2 {
            return "Klinik adını girin."
        }
        if !Self.isValidLicense(draft.licenseNumber) {
            return "Sicil numarası TDB-34-01234 biçiminde olmalı."
        }
        if draft.city.isEmpty {
            return "Şehir seçin."
        }
        if draft.district.trimmingCharacters(in: .whitespaces).count < 2 {
            return "İlçeyi girin."
        }
        if draft.procedures.isEmpty {
            return "En az bir işlem seçin; eşleştirme buna göre yapılır."
        }
        return nil
    }

    func load() async {
        errorMessage = nil
        do {
            async let catalog = api.catalog()
            async let clinic = api.myClinic()
            let (options, existing) = try await (catalog, clinic)
            self.catalog = options
            if let existing {
                draft = existing.draft
                hasClinic = true
                brandsText = existing.brands.joined(separator: ", ")
                languagesText = existing.languages.joined(separator: ", ")
            }
        } catch is CancellationError {
            return
        } catch {
            errorMessage = error.userMessage
        }
        isLoading = false
    }

    /// The clinic's coordinates follow the selected city; the demo does not geocode addresses.
    func selectCity(_ name: String) {
        draft.city = name
        if let location = catalog?.cityLocations.first(where: { $0.name == name }) {
            draft.latitude = location.latitude
            draft.longitude = location.longitude
        }
    }

    func offers(_ procedure: CatalogProcedure) -> Bool {
        draft.procedures.contains { $0.code == procedure.code }
    }

    /// Newly offered procedures start at the reference tariff band.
    func toggle(_ procedure: CatalogProcedure) {
        if let index = draft.procedures.firstIndex(where: { $0.code == procedure.code }) {
            draft.procedures.remove(at: index)
        } else {
            draft.procedures.append(
                ClinicProcedure(code: procedure.code, minPrice: procedure.minPrice, maxPrice: procedure.maxPrice)
            )
        }
    }

    func toggle(equipment code: String) {
        if let index = draft.equipment.firstIndex(of: code) {
            draft.equipment.remove(at: index)
        } else {
            draft.equipment.append(code)
        }
    }

    func toggle(subSpecialty: Specialty) {
        if let index = draft.subSpecialties.firstIndex(of: subSpecialty) {
            draft.subSpecialties.remove(at: index)
        } else {
            draft.subSpecialties.append(subSpecialty)
        }
    }

    func save() async {
        if let validationMessage {
            errorMessage = validationMessage
            return
        }
        isSaving = true
        errorMessage = nil
        defer { isSaving = false }

        var payload = draft
        payload.brands = Self.list(from: brandsText)
        payload.languages = Self.list(from: languagesText)
        payload.subSpecialties.removeAll { $0 == payload.primarySpecialty }
        do {
            draft = try await api.saveClinic(payload).draft
            hasClinic = true
            savedAt = .now
        } catch {
            errorMessage = error.userMessage
        }
    }

    private static func list(from text: String) -> [String] {
        text.split(separator: ",")
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
    }
}
