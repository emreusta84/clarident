import Foundation
@testable import Clarident

struct Unstubbed: Error {}

/// Hand-rolled test double: each call returns its stubbed result and is recorded.
final class MockAPI: ClaridentAPI, @unchecked Sendable {
    var reportResult: Result<Report, Error> = .failure(Unstubbed())
    var matchesResult: Result<[ClinicMatch], Error> = .success([])
    var consultationsResult: Result<[Consultation], Error> = .success([])
    var requestResult: Result<Consultation, Error> = .failure(Unstubbed())
    var updateResult: Result<Consultation, Error> = .failure(Unstubbed())
    var clinicResult: Result<Clinic?, Error> = .success(nil)
    var catalogResult: Result<Catalog, Error> = .success(
        Catalog(
            currency: "TRY",
            procedures: [
                CatalogProcedure(
                    code: "scaling_polish", name: "Diş taşı temizliği", category: "hygiene",
                    unit: "per_case", minPrice: 2000, maxPrice: 4500
                ),
            ],
            cityLocations: [CityLocation(name: "İstanbul", latitude: 41.0082, longitude: 28.9784)],
            equipmentOptions: [EquipmentOption(code: "cbct_3d", label: "3D tomografi (CBCT)")]
        )
    )

    private(set) var uploads: [(image: Data, complaint: String, demoCase: String?)] = []
    private(set) var requests: [(reportID: UUID, clinicID: UUID, message: String)] = []
    private(set) var statusUpdates: [(id: UUID, status: ConsultationStatus)] = []
    private(set) var savedClinics: [ClinicDraft] = []

    func register(_ registration: Registration) async throws -> AuthResponse { throw Unstubbed() }
    func login(email: String, password: String) async throws -> AuthResponse { throw Unstubbed() }
    func currentUser() async throws -> User { throw Unstubbed() }
    func patientProfile() async throws -> PatientProfile { PatientProfile() }
    func savePatientProfile(_ profile: PatientProfile) async throws -> PatientProfile { profile }
    func catalog() async throws -> Catalog { try catalogResult.get() }
    func myClinic() async throws -> Clinic? { try clinicResult.get() }

    func saveClinic(_ draft: ClinicDraft) async throws -> Clinic {
        savedClinics.append(draft)
        throw Unstubbed()
    }

    func reports() async throws -> [Report] { [] }

    func createReport(image: Data, complaint: String, demoCase: String?) async throws -> Report {
        uploads.append((image, complaint, demoCase))
        return try reportResult.get()
    }

    func matches(reportID: UUID) async throws -> [ClinicMatch] { try matchesResult.get() }
    func consultations() async throws -> [Consultation] { try consultationsResult.get() }

    func requestConsultation(
        reportID: UUID, clinicID: UUID, message: String
    ) async throws -> Consultation {
        requests.append((reportID, clinicID, message))
        return try requestResult.get()
    }

    func updateConsultation(id: UUID, status: ConsultationStatus) async throws -> Consultation {
        statusUpdates.append((id, status))
        return try updateResult.get()
    }
}
