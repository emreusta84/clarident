import XCTest
@testable import Clarident

final class ModelDecodingTests: XCTestCase {
    func testDecodesReportFromBackendPayload() throws {
        let report = try Fixtures.report()

        XCTAssertEqual(report.provider, "mock")
        XCTAssertEqual(report.complexityLevel, .low)
        XCTAssertEqual(report.affectedRegions, [.upperAnterior])
        XCTAssertEqual(report.suggestedCategories, [.restorative, .veneers])
        XCTAssertEqual(report.observations.first?.code, "anterior_chipping")
        XCTAssertEqual(report.estimate.currency, "TRY")
        XCTAssertFalse(report.disclaimer.isEmpty)
    }

    func testReportTotalsEqualTheSumOfItems() throws {
        let estimate = try Fixtures.report().estimate

        XCTAssertEqual(estimate.totalMin, estimate.items.map(\.minTotal).reduce(0, +))
        XCTAssertEqual(estimate.totalMax, estimate.items.map(\.maxTotal).reduce(0, +))
    }

    func testDecodesSecondPrecisionUTCDates() throws {
        let report = try Fixtures.report()
        let expected = ISO8601DateFormatter().date(from: "2027-01-01T11:22:05Z")

        XCTAssertEqual(report.createdAt, expected)
    }

    func testDecodesMatchesWithBreakdownAndReasons() throws {
        let matches = try Fixtures.matches()
        let first = try XCTUnwrap(matches.first)

        XCTAssertEqual(matches.count, 2)
        XCTAssertGreaterThanOrEqual(first.matchPercent, matches[1].matchPercent)
        XCTAssertFalse(first.reasons.isEmpty)
        XCTAssertFalse(first.clinic.procedures.isEmpty)
        XCTAssertEqual(first.id, first.clinic.id)
    }

    func testDecodesConsultations() throws {
        let consultation = try XCTUnwrap(Fixtures.consultations().first)

        XCTAssertEqual(consultation.status, .new)
        XCTAssertEqual(consultation.budgetAlignment, .aligned)
        XCTAssertEqual(consultation.patient.fullName, "Deniz Yılmaz")
        XCTAssertFalse(consultation.report.findings.isEmpty)
    }

    func testSnakeCaseEnumRawValues() throws {
        let decoder = APIClient.decoder
        XCTAssertEqual(try decoder.decode([Specialty].self, from: Data(#"["oral_surgery"]"#.utf8)), [.oralSurgery])
        XCTAssertEqual(try decoder.decode([Region].self, from: Data(#"["lower_posterior"]"#.utf8)), [.lowerPosterior])
    }

    func testClinicDraftEncodesSnakeCaseKeys() throws {
        var draft = ClinicDraft()
        draft.licenseNumber = "TDB-34-01234"
        draft.primarySpecialty = .oralSurgery
        draft.procedures = [ClinicProcedure(code: "implant_single", minPrice: 1, maxPrice: 2)]

        let data = try APIClient.encoder.encode(draft)
        let object = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])

        XCTAssertEqual(object["license_number"] as? String, "TDB-34-01234")
        XCTAssertEqual(object["primary_specialty"] as? String, "oral_surgery")
        XCTAssertEqual(object["avg_response_hours"] as? Int, 24)
        let procedure = try XCTUnwrap((object["procedures"] as? [[String: Any]])?.first)
        XCTAssertEqual(procedure["min_price"] as? Int, 1)
    }

    func testPatientProfileOmitsUnsetAge() throws {
        let data = try APIClient.encoder.encode(PatientProfile())
        let object = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])

        XCTAssertNil(object["age"])
        XCTAssertEqual(object["budget_tier"] as? String, "standard")
    }

    func testFormatsTurkishLira() {
        XCTAssertEqual(Formatters.lira(12500), "12.500 ₺")
        XCTAssertEqual(Formatters.priceRange(3000, 7000), "3.000 ₺ – 7.000 ₺")
        XCTAssertEqual(Formatters.priceRange(3000, 3000), "3.000 ₺")
        XCTAssertEqual(Formatters.range(1, 1, unit: "seans"), "1 seans")
        XCTAssertEqual(Formatters.range(2, 4, unit: "seans"), "2–4 seans")
    }
}
