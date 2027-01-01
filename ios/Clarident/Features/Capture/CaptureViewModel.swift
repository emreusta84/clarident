import CoreGraphics
import Foundation
import ImageIO
import Observation

@MainActor
@Observable
final class CaptureViewModel {
    enum Source: Equatable {
        case demo(DemoCase)
        case photo
    }

    struct Selection: Equatable {
        let source: Source
        let imageData: Data
        let quality: ImageQuality?
    }

    var complaint = ""
    private(set) var selection: Selection?
    private(set) var isAnalyzing = false
    private(set) var errorMessage: String?
    var report: Report?

    private let api: ClaridentAPI
    private let analyzer: ImageQualityAnalyzer

    init(api: ClaridentAPI, analyzer: ImageQualityAnalyzer = ImageQualityAnalyzer()) {
        self.api = api
        self.analyzer = analyzer
    }

    var qualityIssues: [ImageQuality.Issue] { selection?.quality?.issues ?? [] }

    var canAnalyze: Bool {
        guard let selection, !isAnalyzing else { return false }
        return selection.quality?.isAcceptable ?? true
    }

    func select(demo: DemoCase, imageData: Data?) {
        guard let imageData else {
            errorMessage = "Demo görseli bulunamadı."
            return
        }
        errorMessage = nil
        selection = Selection(source: .demo(demo), imageData: imageData, quality: nil)
    }

    /// Photos from the camera or library pass the on-device quality gate before upload is allowed.
    func select(photo imageData: Data) {
        guard let image = Self.decode(imageData) else {
            selection = nil
            errorMessage = "Fotoğraf okunamadı. Lütfen başka bir fotoğraf deneyin."
            return
        }
        errorMessage = nil
        selection = Selection(source: .photo, imageData: imageData, quality: analyzer.analyze(image))
    }

    func clearSelection() {
        selection = nil
        errorMessage = nil
    }

    func analyze() async {
        guard let selection, canAnalyze else { return }
        isAnalyzing = true
        errorMessage = nil
        defer { isAnalyzing = false }

        var demoCase: String?
        if case let .demo(demo) = selection.source { demoCase = demo.id }
        do {
            report = try await api.createReport(
                image: selection.imageData,
                complaint: complaint.trimmingCharacters(in: .whitespacesAndNewlines),
                demoCase: demoCase
            )
            self.selection = nil
            complaint = ""
        } catch is CancellationError {
            return
        } catch {
            errorMessage = error.userMessage
        }
    }

    private static func decode(_ data: Data) -> CGImage? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        return CGImageSourceCreateImageAtIndex(source, 0, nil)
    }
}
