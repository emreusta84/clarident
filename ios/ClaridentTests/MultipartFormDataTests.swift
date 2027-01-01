import XCTest
@testable import Clarident

final class MultipartFormDataTests: XCTestCase {
    func testBuildsFieldsAndFileParts() throws {
        var form = MultipartFormData(boundary: "BOUNDARY")
        form.addField("complaint", value: "Ön dişim kırıldı")
        form.addFile("image", filename: "a.jpg", mimeType: "image/jpeg", data: Data([0xFF, 0xD8, 0xFF]))

        let body = form.finalized()
        let expectedPrefix = "--BOUNDARY\r\n"
            + "Content-Disposition: form-data; name=\"complaint\"\r\n\r\n"
            + "Ön dişim kırıldı\r\n"
            + "--BOUNDARY\r\n"
            + "Content-Disposition: form-data; name=\"image\"; filename=\"a.jpg\"\r\n"
            + "Content-Type: image/jpeg\r\n\r\n"

        XCTAssertEqual(form.contentType, "multipart/form-data; boundary=BOUNDARY")
        XCTAssertTrue(body.starts(with: Data(expectedPrefix.utf8)))
        XCTAssertTrue(body.suffix(19).elementsEqual(Data([0xFF, 0xD8, 0xFF]) + Data("\r\n--BOUNDARY--\r\n".utf8)))
    }

    func testFinalizingDoesNotMutateTheForm() {
        var form = MultipartFormData(boundary: "B")
        form.addField("a", value: "1")

        XCTAssertEqual(form.finalized(), form.finalized())
    }

    func testDefaultBoundariesAreUnique() {
        XCTAssertNotEqual(MultipartFormData().boundary, MultipartFormData().boundary)
    }
}
