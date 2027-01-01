import Foundation

struct Registration: Encodable, Sendable {
    let email: String
    let password: String
    let fullName: String
    let role: UserRole
}

protocol ClaridentAPI: Sendable {
    func register(_ registration: Registration) async throws -> AuthResponse
    func login(email: String, password: String) async throws -> AuthResponse
    func currentUser() async throws -> User

    func patientProfile() async throws -> PatientProfile
    func savePatientProfile(_ profile: PatientProfile) async throws -> PatientProfile

    func catalog() async throws -> Catalog
    func myClinic() async throws -> Clinic?
    func saveClinic(_ draft: ClinicDraft) async throws -> Clinic

    func reports() async throws -> [Report]
    func createReport(image: Data, complaint: String, demoCase: String?) async throws -> Report
    func matches(reportID: UUID) async throws -> [ClinicMatch]

    func consultations() async throws -> [Consultation]
    func requestConsultation(reportID: UUID, clinicID: UUID, message: String) async throws -> Consultation
    func updateConsultation(id: UUID, status: ConsultationStatus) async throws -> Consultation
}

struct LiveClaridentAPI: ClaridentAPI {
    let client: APIClient

    func register(_ registration: Registration) async throws -> AuthResponse {
        try await client.send("POST", "auth/register", body: registration, authorized: false)
    }

    func login(email: String, password: String) async throws -> AuthResponse {
        try await client.send(
            "POST", "auth/login", body: ["email": email, "password": password], authorized: false
        )
    }

    func currentUser() async throws -> User {
        try await client.get("auth/me")
    }

    func patientProfile() async throws -> PatientProfile {
        try await client.get("patients/me")
    }

    func savePatientProfile(_ profile: PatientProfile) async throws -> PatientProfile {
        try await client.send("PUT", "patients/me", body: profile)
    }

    func catalog() async throws -> Catalog {
        try await client.get("catalog")
    }

    func myClinic() async throws -> Clinic? {
        do {
            let clinic: Clinic = try await client.get("clinics/me")
            return clinic
        } catch let error as APIError where error.code == "clinic_not_found" {
            return nil
        }
    }

    func saveClinic(_ draft: ClinicDraft) async throws -> Clinic {
        try await client.send("PUT", "clinics/me", body: draft)
    }

    func reports() async throws -> [Report] {
        try await client.get("reports")
    }

    func createReport(image: Data, complaint: String, demoCase: String?) async throws -> Report {
        var form = MultipartFormData()
        form.addField("complaint", value: complaint)
        if let demoCase {
            form.addField("demo_case", value: demoCase)
        }
        form.addFile("image", filename: "intraoral.jpg", mimeType: "image/jpeg", data: image)
        return try await client.upload("reports", form: form)
    }

    func matches(reportID: UUID) async throws -> [ClinicMatch] {
        try await client.get("reports/\(reportID.uuidString.lowercased())/matches")
    }

    func consultations() async throws -> [Consultation] {
        try await client.get("consultations")
    }

    func requestConsultation(
        reportID: UUID, clinicID: UUID, message: String
    ) async throws -> Consultation {
        struct Body: Encodable {
            let reportId: UUID
            let clinicId: UUID
            let message: String
        }
        return try await client.send(
            "POST", "consultations",
            body: Body(reportId: reportID, clinicId: clinicID, message: message)
        )
    }

    func updateConsultation(id: UUID, status: ConsultationStatus) async throws -> Consultation {
        try await client.send(
            "PATCH", "consultations/\(id.uuidString.lowercased())", body: ["status": status.rawValue]
        )
    }
}
