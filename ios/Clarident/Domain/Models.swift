import Foundation

struct User: Codable, Equatable, Identifiable, Sendable {
    let id: UUID
    let email: String
    let fullName: String
    let role: UserRole
}

struct AuthResponse: Codable, Equatable, Sendable {
    let accessToken: String
    let refreshToken: String
    let user: User
}

struct TokenPair: Codable, Equatable, Sendable {
    let accessToken: String
    let refreshToken: String
}

struct PatientProfile: Codable, Equatable, Sendable {
    var age: Int?
    var city: String?
    var anxietyLevel: Int = 2
    var budgetTier: BudgetTier = .standard
    var language: String = "tr"
    var dentalHistory: String = ""
    var allergies: [String] = []
}

struct ClinicProcedure: Codable, Equatable, Hashable, Sendable {
    var code: String
    var minPrice: Int
    var maxPrice: Int
}

/// Editable clinic fields; the payload of `PUT /clinics/me`.
struct ClinicDraft: Codable, Equatable, Sendable {
    var dentistName = ""
    var clinicName = ""
    var licenseNumber = ""
    var city = ""
    var district = ""
    var latitude = 0.0
    var longitude = 0.0
    var primarySpecialty: Specialty = .general
    var subSpecialties: [Specialty] = []
    var yearsExperience = 0
    var languages = ["tr"]
    var procedures: [ClinicProcedure] = []
    var brands: [String] = []
    var equipment: [String] = []
    var priceTier: BudgetTier = .standard
    var acceptsInternational = false
    var avgResponseHours = 24
    var bio = ""
}

struct Clinic: Codable, Equatable, Identifiable, Sendable {
    let id: UUID
    let dentistName: String
    let clinicName: String
    let licenseNumber: String
    let city: String
    let district: String
    let latitude: Double
    let longitude: Double
    let primarySpecialty: Specialty
    let subSpecialties: [Specialty]
    let yearsExperience: Int
    let languages: [String]
    let procedures: [ClinicProcedure]
    let brands: [String]
    let equipment: [String]
    let priceTier: BudgetTier
    let acceptsInternational: Bool
    let avgResponseHours: Int
    let bio: String

    var draft: ClinicDraft {
        ClinicDraft(
            dentistName: dentistName, clinicName: clinicName, licenseNumber: licenseNumber,
            city: city, district: district, latitude: latitude, longitude: longitude,
            primarySpecialty: primarySpecialty, subSpecialties: subSpecialties,
            yearsExperience: yearsExperience, languages: languages, procedures: procedures,
            brands: brands, equipment: equipment, priceTier: priceTier,
            acceptsInternational: acceptsInternational, avgResponseHours: avgResponseHours, bio: bio
        )
    }
}

struct CatalogProcedure: Codable, Equatable, Identifiable, Sendable {
    let code: String
    let name: String
    let category: String
    let unit: String
    let minPrice: Int
    let maxPrice: Int

    var id: String { code }
}

struct CityLocation: Codable, Equatable, Identifiable, Sendable {
    let name: String
    let latitude: Double
    let longitude: Double

    var id: String { name }
}

struct EquipmentOption: Codable, Equatable, Identifiable, Sendable {
    let code: String
    let label: String

    var id: String { code }
}

struct Catalog: Codable, Equatable, Sendable {
    let currency: String
    let procedures: [CatalogProcedure]
    let cityLocations: [CityLocation]
    let equipmentOptions: [EquipmentOption]
}

struct ReportObservation: Codable, Equatable, Identifiable, Sendable {
    let code: String
    let label: String
    let description: String
    let confidence: Double
    let regions: [Region]

    var id: String { code }
}

struct CostItem: Codable, Equatable, Identifiable, Sendable {
    let procedureCode: String
    let name: String
    let category: TreatmentCategory
    let unit: String
    let quantity: Int
    let minTotal: Int
    let maxTotal: Int
    let visitsMin: Int
    let visitsMax: Int

    var id: String { procedureCode }
}

struct CostEstimate: Codable, Equatable, Sendable {
    let currency: String
    let tariffVersion: String
    let items: [CostItem]
    let totalMin: Int
    let totalMax: Int
    let visitsMin: Int
    let visitsMax: Int
    let durationWeeksMin: Int
    let durationWeeksMax: Int
}

struct Report: Codable, Equatable, Identifiable, Hashable, Sendable {
    let id: UUID
    let createdAt: Date
    let complaint: String
    let provider: String
    let observations: [ReportObservation]
    let affectedRegions: [Region]
    let suggestedCategories: [TreatmentCategory]
    let complexityLevel: ComplexityLevel
    let confidenceScore: Double
    let limitations: [String]
    let estimate: CostEstimate
    let disclaimer: String

    static func == (lhs: Report, rhs: Report) -> Bool { lhs.id == rhs.id }
    func hash(into hasher: inout Hasher) { hasher.combine(id) }
}

struct ScoreBreakdown: Codable, Equatable, Sendable {
    let semantic: Double
    let specialty: Double
    let expertise: Double
    let fit: Double
}

struct ClinicMatch: Codable, Equatable, Identifiable, Sendable {
    let clinic: Clinic
    let matchPercent: Int
    let distanceKm: Double?
    let reasons: [String]
    let summary: String
    let breakdown: ScoreBreakdown

    var id: UUID { clinic.id }
}

struct ClinicBrief: Codable, Equatable, Sendable {
    let id: UUID
    let clinicName: String
    let dentistName: String
    let city: String
    let district: String
}

struct PatientBrief: Codable, Equatable, Sendable {
    let fullName: String
    let age: Int?
    let city: String?
    let budgetTier: BudgetTier
    let anxietyLevel: Int
    let allergies: [String]
}

struct ReportSummary: Codable, Equatable, Sendable {
    let id: UUID
    let complaint: String
    let findings: [String]
    let suggestedCategories: [TreatmentCategory]
    let complexityLevel: ComplexityLevel
    let confidenceScore: Double
    let estimate: CostEstimate
}

struct Consultation: Codable, Equatable, Identifiable, Sendable {
    let id: UUID
    var status: ConsultationStatus
    let createdAt: Date
    let message: String
    let matchPercent: Int
    let budgetAlignment: BudgetAlignment
    let clinic: ClinicBrief
    let patient: PatientBrief
    let report: ReportSummary
}

struct DemoCase: Identifiable, Equatable, Sendable {
    let id: String
    let title: String
    let subtitle: String

    var imageURL: URL? {
        Bundle.main.url(forResource: id, withExtension: "jpg")
    }

    static let all = [
        DemoCase(
            id: "crowding_discoloration",
            title: "Çapraşıklık ve renklenme",
            subtitle: "Alt ön dişlerde sıkışıklık, yüzeysel lekeler"
        ),
        DemoCase(
            id: "chipped_anterior",
            title: "Ön dişte kırık",
            subtitle: "Üst kesici dişte kenar kırığı"
        ),
        DemoCase(
            id: "recession_missing",
            title: "Diş eti çekilmesi ve eksik diş",
            subtitle: "Çekilme, eksik arka dişler"
        ),
    ]
}
