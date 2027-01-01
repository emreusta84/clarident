import Foundation

enum UserRole: String, Codable, Sendable {
    case patient, dentist
}

enum BudgetTier: String, Codable, CaseIterable, Identifiable, Sendable {
    case economy, standard, premium

    var id: String { rawValue }

    var title: String {
        switch self {
        case .economy: "Ekonomik"
        case .standard: "Standart"
        case .premium: "Premium"
        }
    }
}

enum ComplexityLevel: String, Codable, Sendable {
    case low, moderate, complex

    var title: String {
        switch self {
        case .low: "Düşük"
        case .moderate: "Orta"
        case .complex: "Yüksek"
        }
    }
}

enum ConsultationStatus: String, Codable, CaseIterable, Identifiable, Sendable {
    case new, reviewed, scheduled, archived

    var id: String { rawValue }

    var title: String {
        switch self {
        case .new: "Yeni"
        case .reviewed: "İncelendi"
        case .scheduled: "Randevu verildi"
        case .archived: "Arşiv"
        }
    }
}

enum Specialty: String, Codable, CaseIterable, Identifiable, Sendable {
    case general, prosthodontics, orthodontics, implantology, endodontics
    case periodontology, cosmetic
    case oralSurgery = "oral_surgery"
    case pedodontics

    var id: String { rawValue }

    var title: String {
        switch self {
        case .general: "Genel diş hekimliği"
        case .prosthodontics: "Protetik diş tedavisi"
        case .orthodontics: "Ortodonti"
        case .implantology: "İmplantoloji"
        case .endodontics: "Endodonti"
        case .periodontology: "Periodontoloji"
        case .cosmetic: "Estetik diş hekimliği"
        case .oralSurgery: "Ağız ve çene cerrahisi"
        case .pedodontics: "Pedodonti"
        }
    }
}

enum TreatmentCategory: String, Codable, Sendable {
    case hygiene, whitening, restorative, veneers, crowns
    case orthodontics, periodontal, endodontic, implant, extraction

    var title: String {
        switch self {
        case .hygiene: "Temizlik"
        case .whitening: "Beyazlatma"
        case .restorative: "Dolgu ve onarım"
        case .veneers: "Lamina kaplama"
        case .crowns: "Kron kaplama"
        case .orthodontics: "Ortodonti"
        case .periodontal: "Diş eti tedavisi"
        case .endodontic: "Kanal tedavisi"
        case .implant: "İmplant"
        case .extraction: "Çekim"
        }
    }
}

enum Region: String, Codable, Sendable {
    case upperAnterior = "upper_anterior"
    case upperPosterior = "upper_posterior"
    case lowerAnterior = "lower_anterior"
    case lowerPosterior = "lower_posterior"
    case gingiva

    var title: String {
        switch self {
        case .upperAnterior: "Üst ön dişler"
        case .upperPosterior: "Üst arka dişler"
        case .lowerAnterior: "Alt ön dişler"
        case .lowerPosterior: "Alt arka dişler"
        case .gingiva: "Diş eti"
        }
    }
}

enum BudgetAlignment: String, Codable, Sendable {
    case aligned, near, mismatch

    var title: String {
        switch self {
        case .aligned: "Bütçe uyumlu"
        case .near: "Bütçe yakın"
        case .mismatch: "Bütçe farklı"
        }
    }
}
