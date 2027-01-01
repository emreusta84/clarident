import XCTest
@testable import Clarident

final class APIClientTests: XCTestCase {
    private let baseURL = URL(string: "http://api.test")!
    private let userJSON = """
    {"id":"6F9619FF-8B86-D011-B42D-00C04FC964FF","email":"hasta@clarident.app",
     "full_name":"Deniz Yılmaz","role":"patient","created_at":"2027-01-01T10:00:00Z"}
    """

    private func makeClient(
        tokens: TokenStore, handler: @escaping StubURLProtocol.Handler
    ) -> APIClient {
        APIClient(baseURL: baseURL, session: StubURLProtocol.install(handler), tokens: tokens)
    }

    func testAttachesBearerTokenAndDecodesSnakeCase() async throws {
        let tokens = InMemoryTokenStore(tokens: TokenPair(accessToken: "access-1", refreshToken: "refresh-1"))
        let client = makeClient(tokens: tokens) { _ in .json(200, self.userJSON) }

        let user: User = try await client.get("auth/me")

        XCTAssertEqual(user.fullName, "Deniz Yılmaz")
        XCTAssertEqual(user.role, .patient)
        let request = try XCTUnwrap(StubURLProtocol.requests.first)
        XCTAssertEqual(request.url?.absoluteString, "http://api.test/api/v1/auth/me")
        XCTAssertEqual(request.value(forHTTPHeaderField: "Authorization"), "Bearer access-1")
    }

    func testMapsServerErrorEnvelope() async {
        let client = makeClient(tokens: InMemoryTokenStore()) { _ in
            .json(422, #"{"detail":{"code":"not_dental_image","message":"Bu fotoğrafta ağız içi görünmüyor."}}"#)
        }

        do {
            let _: User = try await client.get("auth/me")
            XCTFail("expected an error")
        } catch {
            XCTAssertEqual(
                error as? APIError,
                .server(status: 422, code: "not_dental_image", message: "Bu fotoğrafta ağız içi görünmüyor.")
            )
            XCTAssertEqual(error.userMessage, "Bu fotoğrafta ağız içi görünmüyor.")
        }
    }

    func testUnrecognisedErrorBodyBecomesInvalidResponse() async {
        let client = makeClient(tokens: InMemoryTokenStore()) { _ in .json(500, "Internal Server Error") }

        do {
            let _: User = try await client.get("auth/me")
            XCTFail("expected an error")
        } catch {
            XCTAssertEqual(error as? APIError, .invalidResponse)
        }
    }

    func testRefreshesExpiredAccessTokenAndRetriesOnce() async throws {
        let tokens = InMemoryTokenStore(tokens: TokenPair(accessToken: "stale", refreshToken: "refresh-1"))
        let client = makeClient(tokens: tokens) { request in
            if request.url?.path == "/api/v1/auth/refresh" {
                return .json(200, #"{"access_token":"fresh","refresh_token":"refresh-2","token_type":"bearer"}"#)
            }
            if request.value(forHTTPHeaderField: "Authorization") == "Bearer fresh" {
                return .json(200, self.userJSON)
            }
            return .json(401, #"{"detail":{"code":"invalid_token","message":"Oturumunuzun süresi doldu."}}"#)
        }

        let user: User = try await client.get("auth/me")

        XCTAssertEqual(user.email, "hasta@clarident.app")
        XCTAssertEqual(tokens.load(), TokenPair(accessToken: "fresh", refreshToken: "refresh-2"))
        XCTAssertEqual(
            StubURLProtocol.requests.compactMap { $0.url?.path },
            ["/api/v1/auth/me", "/api/v1/auth/refresh", "/api/v1/auth/me"]
        )
        let refresh = StubURLProtocol.requests[1]
        XCTAssertNil(refresh.value(forHTTPHeaderField: "Authorization"))
        let body = try XCTUnwrap(refresh.bodyData)
        XCTAssertEqual(try JSONDecoder().decode([String: String].self, from: body), ["refresh_token": "refresh-1"])
    }

    func testFailedRefreshClearsTokensAndExpiresSession() async {
        let tokens = InMemoryTokenStore(tokens: TokenPair(accessToken: "stale", refreshToken: "revoked"))
        let client = makeClient(tokens: tokens) { _ in
            .json(401, #"{"detail":{"code":"invalid_token","message":"Oturumunuzun süresi doldu."}}"#)
        }
        let expired = expectation(forNotification: .sessionExpired, object: nil)

        do {
            let _: User = try await client.get("auth/me")
            XCTFail("expected an error")
        } catch {
            XCTAssertEqual(error as? APIError, .sessionExpired)
        }

        XCTAssertNil(tokens.load())
        await fulfillment(of: [expired], timeout: 2)
    }

    func testLoginFailureIsNotTreatedAsExpiredSession() async {
        let tokens = InMemoryTokenStore()
        let api = LiveClaridentAPI(client: makeClient(tokens: tokens) { _ in
            .json(401, #"{"detail":{"code":"invalid_credentials","message":"E-posta veya şifre hatalı."}}"#)
        })

        do {
            _ = try await api.login(email: "a@b.co", password: "wrong")
            XCTFail("expected an error")
        } catch {
            XCTAssertEqual((error as? APIError)?.code, "invalid_credentials")
        }
        XCTAssertEqual(StubURLProtocol.requests.count, 1)
    }

    func testMissingClinicIsNilRatherThanAnError() async throws {
        let tokens = InMemoryTokenStore(tokens: TokenPair(accessToken: "a", refreshToken: "r"))
        let api = LiveClaridentAPI(client: makeClient(tokens: tokens) { _ in
            .json(404, #"{"detail":{"code":"clinic_not_found","message":"Henüz bir klinik profili oluşturmadınız."}}"#)
        })

        let clinic = try await api.myClinic()

        XCTAssertNil(clinic)
    }

    func testReportUploadSendsMultipartWithDemoCase() async throws {
        let tokens = InMemoryTokenStore(tokens: TokenPair(accessToken: "a", refreshToken: "r"))
        let reportJSON = String(decoding: try Fixtures.data("report"), as: UTF8.self)
        let api = LiveClaridentAPI(client: makeClient(tokens: tokens) { _ in .json(201, reportJSON) })

        let report = try await api.createReport(
            image: Data([0xFF, 0xD8, 0xFF]), complaint: "Ön dişim kırıldı", demoCase: "chipped_anterior"
        )

        XCTAssertEqual(report.observations.count, 2)
        let request = try XCTUnwrap(StubURLProtocol.requests.first)
        XCTAssertEqual(request.httpMethod, "POST")
        XCTAssertEqual(request.url?.path, "/api/v1/reports")
        XCTAssertTrue(request.value(forHTTPHeaderField: "Content-Type")?.hasPrefix("multipart/form-data; boundary=") == true)
        let body = String(decoding: try XCTUnwrap(request.bodyData), as: UTF8.self)
        XCTAssertTrue(body.contains("name=\"demo_case\"\r\n\r\nchipped_anterior\r\n"))
        XCTAssertTrue(body.contains("name=\"complaint\"\r\n\r\nÖn dişim kırıldı\r\n"))
        XCTAssertTrue(body.contains("name=\"image\"; filename=\"intraoral.jpg\""))
    }

    func testStatusUpdateUsesPatchWithLowercaseID() async throws {
        let tokens = InMemoryTokenStore(tokens: TokenPair(accessToken: "a", refreshToken: "r"))
        let consultation = try XCTUnwrap(Fixtures.consultations().first)
        let payload = try JSONSerialization.jsonObject(with: Fixtures.data("consultations")) as? [Any]
        let first = try JSONSerialization.data(withJSONObject: try XCTUnwrap(payload?.first))
        let api = LiveClaridentAPI(client: makeClient(tokens: tokens) { _ in
            StubURLProtocol.Response(status: 200, body: first)
        })

        _ = try await api.updateConsultation(id: consultation.id, status: .scheduled)

        let request = try XCTUnwrap(StubURLProtocol.requests.first)
        XCTAssertEqual(request.httpMethod, "PATCH")
        XCTAssertEqual(
            request.url?.path, "/api/v1/consultations/\(consultation.id.uuidString.lowercased())"
        )
        let body = try XCTUnwrap(request.bodyData)
        XCTAssertEqual(try JSONDecoder().decode([String: String].self, from: body), ["status": "scheduled"])
    }
}
