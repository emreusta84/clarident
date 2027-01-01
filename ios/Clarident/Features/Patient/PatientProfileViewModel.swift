import Foundation
import Observation

@MainActor
@Observable
final class PatientProfileViewModel {
    var profile = PatientProfile()
    var ageText = ""
    var allergiesText = ""
    private(set) var cities: [String] = []
    private(set) var isLoading = true
    private(set) var isSaving = false
    private(set) var savedAt: Date?
    private(set) var errorMessage: String?

    private let api: ClaridentAPI

    init(api: ClaridentAPI) {
        self.api = api
    }

    var ageIsValid: Bool {
        ageText.isEmpty || Int(ageText).map { (1...120).contains($0) } == true
    }

    func load() async {
        errorMessage = nil
        do {
            async let profile = api.patientProfile()
            async let catalog = api.catalog()
            let (loaded, options) = try await (profile, catalog)
            self.profile = loaded
            ageText = loaded.age.map(String.init) ?? ""
            allergiesText = loaded.allergies.joined(separator: ", ")
            cities = options.cityLocations.map(\.name)
        } catch is CancellationError {
            return
        } catch {
            errorMessage = error.userMessage
        }
        isLoading = false
    }

    func save() async {
        guard ageIsValid else {
            errorMessage = "Yaş 1 ile 120 arasında olmalı."
            return
        }
        isSaving = true
        errorMessage = nil
        defer { isSaving = false }

        var draft = profile
        draft.age = Int(ageText)
        draft.allergies = allergiesText
            .split(separator: ",")
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
        do {
            profile = try await api.savePatientProfile(draft)
            savedAt = .now
        } catch {
            errorMessage = error.userMessage
        }
    }
}
