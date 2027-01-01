import Accelerate
import CoreGraphics
import Foundation

struct ImageQuality: Equatable, Sendable {
    enum Issue: String, Equatable, Sendable {
        case tooDark, tooBright, blurry

        var message: String {
            switch self {
            case .tooDark: "Fotoğraf çok karanlık. Daha aydınlık bir ortamda ya da flaşla deneyin."
            case .tooBright: "Fotoğraf çok parlak. Işığı doğrudan ağza tutmayın."
            case .blurry: "Fotoğraf bulanık. Telefonu sabit tutup yeniden çekin."
            }
        }
    }

    /// Mean luminance in 0...1.
    let brightness: Double
    /// Variance of the Laplacian; low values mean few sharp edges.
    let sharpness: Double
    let issues: [Issue]

    var isAcceptable: Bool { issues.isEmpty }
}

/// On-device gate that rejects unusable frames before they are uploaded.
struct ImageQualityAnalyzer: Sendable {
    var minBrightness = 0.18
    var maxBrightness = 0.92
    var minSharpness = 60.0
    /// Frames are analysed at this edge length so thresholds do not depend on camera resolution.
    var sampleSize = 256

    func analyze(_ image: CGImage) -> ImageQuality {
        let side = sampleSize
        var pixels = [UInt8](repeating: 0, count: side * side)
        let drawn = pixels.withUnsafeMutableBytes { buffer -> Bool in
            guard let context = CGContext(
                data: buffer.baseAddress,
                width: side,
                height: side,
                bitsPerComponent: 8,
                bytesPerRow: side,
                space: CGColorSpaceCreateDeviceGray(),
                bitmapInfo: CGImageAlphaInfo.none.rawValue
            ) else { return false }
            context.interpolationQuality = .medium
            context.draw(image, in: CGRect(x: 0, y: 0, width: side, height: side))
            return true
        }
        guard drawn else {
            return ImageQuality(brightness: 0, sharpness: 0, issues: [.tooDark])
        }

        let luminance = vDSP.integerToFloatingPoint(pixels, floatingPointType: Float.self)
        let brightness = Double(vDSP.mean(luminance)) / 255
        let sharpness = laplacianVariance(luminance, side: side)

        var issues: [ImageQuality.Issue] = []
        if brightness < minBrightness { issues.append(.tooDark) }
        if brightness > maxBrightness { issues.append(.tooBright) }
        if sharpness < minSharpness { issues.append(.blurry) }
        return ImageQuality(brightness: brightness, sharpness: sharpness, issues: issues)
    }

    private func laplacianVariance(_ luminance: [Float], side: Int) -> Double {
        var response = [Float]()
        response.reserveCapacity((side - 2) * (side - 2))
        for y in 1..<(side - 1) {
            let row = y * side
            for x in 1..<(side - 1) {
                let index = row + x
                response.append(
                    luminance[index - side] + luminance[index + side]
                        + luminance[index - 1] + luminance[index + 1]
                        - 4 * luminance[index]
                )
            }
        }
        let mean = vDSP.mean(response)
        let meanSquare = vDSP.meanSquare(response)
        return Double(meanSquare - mean * mean)
    }
}
