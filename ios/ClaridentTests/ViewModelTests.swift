import XCTest
@testable import Clarident

@MainActor
final class CaptureViewModelTests: XCTestCase {
    private let api = MockAPI()
    private lazy var model = CaptureViewModel(api: api)

    func testNothingSelectedCannotAnalyze() {
        XCTAssertFalse(model.canAnalyze)
    }

    func testDemoCaseSkipsQualityGateAndSendsCaseID() async throws {
        api.reportResult = .success(try Fixtures.report())
        model.complaint = "  Ön dişim kırıldı \n"

        model.select(demo: DemoCase.all[1], imageData: Data([1, 2, 3]))
        XCTAssertTrue(model.canAnalyze)
        await model.analyze()

        XCTAssertNotNil(model.report)
        XCTAssertEqual(api.uploads.count, 1)
        XCTAssertEqual(api.uploads.first?.demoCase, "chipped_anterior")
        XCTAssertEqual(api.uploads.first?.complaint, "Ön dişim kırıldı")
        XCTAssertNil(model.selection)
    }

    func testMissingDemoImageShowsError() {
        model.select(demo: DemoCase.all[0], imageData: nil)

        XCTAssertNil(model.selection)
        XCTAssertNotNil(model.errorMessage)
    }

    func testBlurryPhotoIsBlockedBeforeUpload() async {
        model.select(photo: TestImages.jpeg(TestImages.gradient()))

        XCTAssertEqual(model.qualityIssues, [.blurry])
        XCTAssertFalse(model.canAnalyze)
        await model.analyze()
        XCTAssertTrue(api.uploads.isEmpty)
    }

    func testSharpPhotoUploadsWithoutDemoCase() async throws {
        api.reportResult = .success(try Fixtures.report())

        model.select(photo: TestImages.jpeg(TestImages.checkerboard()))
        XCTAssertTrue(model.qualityIssues.isEmpty)
        await model.analyze()

        XCTAssertEqual(api.uploads.count, 1)
        XCTAssertNil(api.uploads.first?.demoCase)
    }

    func testUnreadablePhotoIsRejected() {
        model.select(photo: Data("not an image".utf8))

        XCTAssertNil(model.selection)
        XCTAssertNotNil(model.errorMessage)
    }

    func testGuardrailRejectionKeepsSelectionAndShowsServerMessage() async {
        api.reportResult = .failure(
            APIError.server(status: 422, code: "not_dental_image", message: "Bu fotoğrafta ağız içi görünmüyor.")
        )
        model.select(demo: DemoCase.all[0], imageData: Data([1]))

        await model.analyze()

        XCTAssertNil(model.report)
        XCTAssertEqual(model.errorMessage, "Bu fotoğrafta ağız içi görünmüyor.")
        XCTAssertNotNil(model.selection)
        XCTAssertFalse(model.isAnalyzing)
    }
}

@MainActor
final class MatchesViewModelTests: XCTestCase {
    private let api = MockAPI()

    private func makeModel() throws -> MatchesViewModel {
        api.matchesResult = .success(try Fixtures.matches())
        return MatchesViewModel(report: try Fixtures.report(), api: api)
    }

    func testLoadKeepsServerRanking() async throws {
        let model = try makeModel()

        await model.load()

        XCTAssertEqual(model.matches.map(\.id), try Fixtures.matches().map(\.id))
        XCTAssertFalse(model.isLoading)
        XCTAssertNil(model.errorMessage)
    }

    func testLoadFailureSurfacesMessage() async throws {
        let model = try makeModel()
        api.matchesResult = .failure(APIError.offline)

        await model.load()

        XCTAssertTrue(model.matches.isEmpty)
        XCTAssertEqual(model.errorMessage, APIError.offline.errorDescription)
    }

    func testRequestMarksClinicAsRequested() async throws {
        let model = try makeModel()
        await model.load()
        let match = try XCTUnwrap(model.matches.first)
        api.requestResult = .success(try XCTUnwrap(Fixtures.consultations().first))

        let sent = await model.requestConsultation(with: match, message: " Merhaba ")

        XCTAssertTrue(sent)
        XCTAssertTrue(model.hasRequested(match))
        XCTAssertFalse(model.hasRequested(model.matches[1]))
        XCTAssertEqual(api.requests.first?.clinicID, match.clinic.id)
        XCTAssertEqual(api.requests.first?.reportID, model.report.id)
        XCTAssertEqual(api.requests.first?.message, "Merhaba")
    }

    func testDuplicateRequestIsTreatedAsAlreadySent() async throws {
        let model = try makeModel()
        await model.load()
        let match = try XCTUnwrap(model.matches.first)
        api.requestResult = .failure(
            APIError.server(status: 409, code: "already_requested", message: "Zaten talep gönderdiniz.")
        )

        let sent = await model.requestConsultation(with: match, message: "")

        XCTAssertTrue(sent)
        XCTAssertTrue(model.hasRequested(match))
        XCTAssertNil(model.errorMessage)
    }

    func testFailedRequestLeavesClinicUnrequested() async throws {
        let model = try makeModel()
        await model.load()
        let match = try XCTUnwrap(model.matches.first)
        api.requestResult = .failure(APIError.offline)

        let sent = await model.requestConsultation(with: match, message: "")

        XCTAssertFalse(sent)
        XCTAssertFalse(model.hasRequested(match))
        XCTAssertNotNil(model.errorMessage)
    }
}

@MainActor
final class LeadsViewModelTests: XCTestCase {
    private let api = MockAPI()

    private func loadedModel() async throws -> LeadsViewModel {
        api.consultationsResult = .success(try Fixtures.consultations())
        let model = LeadsViewModel(api: api)
        await model.load()
        return model
    }

    func testDefaultFilterHidesArchivedLeads() async throws {
        let model = try await loadedModel()
        let lead = try XCTUnwrap(model.leads.first)
        var archived = lead
        archived.status = .archived
        api.updateResult = .success(archived)

        await model.setStatus(.archived, for: lead)

        XCTAssertEqual(model.leads.count, 2)
        XCTAssertFalse(model.visibleLeads.contains { $0.id == lead.id })
        model.filter = .archived
        XCTAssertEqual(model.visibleLeads.map(\.id), [lead.id])
        XCTAssertEqual(model.count(for: .archived), 1)
    }

    func testStatusChangeIsSentToServer() async throws {
        let model = try await loadedModel()
        let lead = try XCTUnwrap(model.leads.first)
        var scheduled = lead
        scheduled.status = .scheduled
        api.updateResult = .success(scheduled)

        await model.setStatus(.scheduled, for: lead)

        XCTAssertEqual(api.statusUpdates.first?.id, lead.id)
        XCTAssertEqual(api.statusUpdates.first?.status, .scheduled)
        XCTAssertEqual(model.leads.first?.status, .scheduled)
    }

    func testRejectedStatusChangeRollsBack() async throws {
        let model = try await loadedModel()
        let lead = try XCTUnwrap(model.leads.first)
        api.updateResult = .failure(APIError.offline)

        await model.setStatus(.scheduled, for: lead)

        XCTAssertEqual(model.leads.first?.status, lead.status)
        XCTAssertNotNil(model.errorMessage)
    }

    func testUnchangedStatusMakesNoRequest() async throws {
        let model = try await loadedModel()
        let lead = try XCTUnwrap(model.leads.first)

        await model.setStatus(lead.status, for: lead)

        XCTAssertTrue(api.statusUpdates.isEmpty)
    }
}

@MainActor
final class FormValidationTests: XCTestCase {
    func testLoginRequiresEmailAndPassword() {
        let model = AuthViewModel()
        XCTAssertFalse(model.canSubmit)

        model.email = "hasta@clarident.app"
        XCTAssertFalse(model.canSubmit)

        model.password = "x"
        XCTAssertTrue(model.canSubmit)
    }

    func testRegistrationRequiresNameAndEightCharacterPassword() {
        let model = AuthViewModel()
        model.mode = .register
        model.email = "yeni@clarident.app"
        model.password = "1234567"
        model.fullName = "Ada Lovelace"
        XCTAssertEqual(model.validationMessage, "Şifre en az 8 karakter olmalı.")

        model.password = "12345678"
        XCTAssertNil(model.validationMessage)

        model.fullName = " "
        XCTAssertNotNil(model.validationMessage)
    }

    func testDemoAccountPrefill() {
        let model = AuthViewModel()
        model.mode = .register

        model.fillDemo(role: .dentist)

        XCTAssertEqual(model.mode, .login)
        XCTAssertEqual(model.email, "klinik01@clarident.app")
        XCTAssertTrue(model.canSubmit)
    }

    func testLicenseNumberFormat() {
        XCTAssertTrue(ClinicProfileViewModel.isValidLicense("TDB-34-01234"))
        XCTAssertFalse(ClinicProfileViewModel.isValidLicense("TDB-34-1234"))
        XCTAssertFalse(ClinicProfileViewModel.isValidLicense("tdb-34-01234"))
        XCTAssertFalse(ClinicProfileViewModel.isValidLicense("TDB-34-012345"))
    }

    func testNewClinicStartsFromDentistNameAndTariffPrices() async throws {
        let api = MockAPI()
        let model = ClinicProfileViewModel(api: api, dentistName: "Dr. Ada Lovelace")
        await model.load()
        let procedure = try XCTUnwrap(model.catalog?.procedures.first)

        XCTAssertFalse(model.hasClinic)
        XCTAssertEqual(model.draft.dentistName, "Dr. Ada Lovelace")

        model.selectCity("İstanbul")
        model.toggle(procedure)

        XCTAssertEqual(model.draft.latitude, 41.0082, accuracy: 0.0001)
        XCTAssertEqual(
            model.draft.procedures,
            [ClinicProcedure(code: "scaling_polish", minPrice: 2000, maxPrice: 4500)]
        )
        model.toggle(procedure)
        XCTAssertTrue(model.draft.procedures.isEmpty)
    }

    func testInvalidClinicIsNotSent() async {
        let api = MockAPI()
        let model = ClinicProfileViewModel(api: api, dentistName: "Dr. Ada Lovelace")
        await model.load()
        model.draft.clinicName = "Lovelace Diş"
        model.draft.licenseNumber = "12345"

        await model.save()

        XCTAssertTrue(api.savedClinics.isEmpty)
        XCTAssertEqual(model.errorMessage, "Sicil numarası TDB-34-01234 biçiminde olmalı.")
    }
}
