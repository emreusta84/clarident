import Foundation
import XCTest
@testable import Clarident

enum Fixtures {
    private final class Marker {}

    static func data(_ name: String) throws -> Data {
        let url = try XCTUnwrap(
            Bundle(for: Marker.self).url(forResource: name, withExtension: "json"),
            "missing fixture \(name).json"
        )
        return try Data(contentsOf: url)
    }

    static func decode<T: Decodable>(_ type: T.Type, from name: String) throws -> T {
        try APIClient.decoder.decode(type, from: data(name))
    }

    static func report() throws -> Report { try decode(Report.self, from: "report") }
    static func matches() throws -> [ClinicMatch] { try decode([ClinicMatch].self, from: "matches") }
    static func consultations() throws -> [Consultation] {
        try decode([Consultation].self, from: "consultations")
    }
}
