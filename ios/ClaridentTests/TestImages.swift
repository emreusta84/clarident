import CoreGraphics
import Foundation
import UIKit

enum TestImages {
    /// High-contrast checkerboard: plenty of edges, mid brightness.
    static func checkerboard(side: Int = 512, cell: Int = 16, dark: CGFloat = 0.2, light: CGFloat = 0.8) -> CGImage {
        render(side: side) { context in
            for row in 0..<(side / cell) {
                for column in 0..<(side / cell) {
                    let value = (row + column).isMultiple(of: 2) ? dark : light
                    context.setFillColor(gray: value, alpha: 1)
                    context.fill(CGRect(x: column * cell, y: row * cell, width: cell, height: cell))
                }
            }
        }
    }

    /// Smooth left-to-right ramp: no sharp edges at all, like a badly defocused frame.
    static func gradient(side: Int = 512, from: CGFloat = 0.35, to: CGFloat = 0.65) -> CGImage {
        render(side: side) { context in
            for x in 0..<side {
                let value = from + (to - from) * CGFloat(x) / CGFloat(side)
                context.setFillColor(gray: value, alpha: 1)
                context.fill(CGRect(x: x, y: 0, width: 1, height: side))
            }
        }
    }

    static func jpeg(_ image: CGImage) -> Data {
        UIImage(cgImage: image).jpegData(compressionQuality: 0.9)!
    }

    private static func render(side: Int, draw: (CGContext) -> Void) -> CGImage {
        let context = CGContext(
            data: nil, width: side, height: side, bitsPerComponent: 8, bytesPerRow: 0,
            space: CGColorSpaceCreateDeviceRGB(),
            bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue
        )!
        draw(context)
        return context.makeImage()!
    }
}
