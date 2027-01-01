import XCTest
@testable import Clarident

final class ImageQualityAnalyzerTests: XCTestCase {
    private let analyzer = ImageQualityAnalyzer()

    func testSharpWellLitImageIsAccepted() {
        let quality = analyzer.analyze(TestImages.checkerboard())

        XCTAssertTrue(quality.isAcceptable, "issues: \(quality.issues)")
        XCTAssertEqual(quality.brightness, 0.5, accuracy: 0.05)
        XCTAssertGreaterThan(quality.sharpness, analyzer.minSharpness)
    }

    func testEdgelessImageIsFlaggedAsBlurry() {
        let quality = analyzer.analyze(TestImages.gradient())

        XCTAssertEqual(quality.issues, [.blurry])
    }

    func testDarkImageIsFlagged() {
        let quality = analyzer.analyze(TestImages.checkerboard(dark: 0.02, light: 0.12))

        XCTAssertTrue(quality.issues.contains(.tooDark))
        XCTAssertLessThan(quality.brightness, analyzer.minBrightness)
    }

    func testOverexposedImageIsFlagged() {
        let quality = analyzer.analyze(TestImages.checkerboard(dark: 0.95, light: 1))

        XCTAssertTrue(quality.issues.contains(.tooBright))
    }

    func testSharpImageScoresHigherThanSoftImage() {
        let sharp = analyzer.analyze(TestImages.checkerboard())
        let soft = analyzer.analyze(TestImages.gradient())

        XCTAssertGreaterThan(sharp.sharpness, soft.sharpness * 10)
    }

    func testResultDoesNotDependOnSourceResolution() {
        let small = analyzer.analyze(TestImages.checkerboard(side: 512, cell: 32))
        let large = analyzer.analyze(TestImages.checkerboard(side: 2048, cell: 128))

        XCTAssertEqual(small.brightness, large.brightness, accuracy: 0.02)
        XCTAssertEqual(small.isAcceptable, large.isAcceptable)
    }

    func testThresholdsAreConfigurable() {
        var strict = ImageQualityAnalyzer()
        strict.minSharpness = .greatestFiniteMagnitude

        XCTAssertEqual(strict.analyze(TestImages.checkerboard()).issues, [.blurry])
    }
}
