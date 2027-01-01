import AVFoundation
import UIKit

enum CameraError: LocalizedError {
    case unavailable, denied, captureFailed

    var errorDescription: String? {
        switch self {
        case .unavailable: "Bu cihazda kamera kullanılamıyor. Galeriden seçin ya da bir demo vaka deneyin."
        case .denied: "Kamera izni verilmedi. Ayarlar'dan Clarident için kamerayı açabilirsiniz."
        case .captureFailed: "Fotoğraf çekilemedi. Lütfen yeniden deneyin."
        }
    }
}

/// Owns the capture session. Session work runs on a private queue so the main thread never blocks.
final class CameraService: NSObject, @unchecked Sendable {
    let session = AVCaptureSession()

    private let output = AVCapturePhotoOutput()
    private let queue = DispatchQueue(label: "app.clarident.camera")
    private var device: AVCaptureDevice?
    private var continuation: CheckedContinuation<Data, Error>?

    func start() async throws {
        guard await Self.requestAccess() else { throw CameraError.denied }
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            queue.async {
                do {
                    try self.configureIfNeeded()
                    if !self.session.isRunning { self.session.startRunning() }
                    continuation.resume()
                } catch {
                    continuation.resume(throwing: error)
                }
            }
        }
    }

    func stop() {
        queue.async {
            if self.session.isRunning { self.session.stopRunning() }
        }
    }

    func setTorch(_ enabled: Bool) {
        queue.async {
            guard let device = self.device, device.hasTorch,
                  (try? device.lockForConfiguration()) != nil
            else { return }
            device.torchMode = enabled ? .on : .off
            device.unlockForConfiguration()
        }
    }

    func capturePhoto() async throws -> Data {
        try await withCheckedThrowingContinuation { continuation in
            queue.async {
                guard self.session.isRunning, self.continuation == nil else {
                    continuation.resume(throwing: CameraError.captureFailed)
                    return
                }
                self.continuation = continuation
                let settings = AVCapturePhotoSettings(format: [AVVideoCodecKey: AVVideoCodecType.jpeg])
                self.output.capturePhoto(with: settings, delegate: self)
            }
        }
    }

    private static func requestAccess() async -> Bool {
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized: true
        case .notDetermined: await AVCaptureDevice.requestAccess(for: .video)
        default: false
        }
    }

    private func configureIfNeeded() throws {
        guard session.inputs.isEmpty else { return }
        guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back),
              let input = try? AVCaptureDeviceInput(device: device),
              session.canAddInput(input), session.canAddOutput(output)
        else { throw CameraError.unavailable }

        session.beginConfiguration()
        session.sessionPreset = .photo
        session.addInput(input)
        session.addOutput(output)
        session.commitConfiguration()

        // Intraoral shots are taken at arm's length or closer; bias focus to the near range.
        if (try? device.lockForConfiguration()) != nil {
            if device.isFocusModeSupported(.continuousAutoFocus) {
                device.focusMode = .continuousAutoFocus
            }
            if device.isAutoFocusRangeRestrictionSupported {
                device.autoFocusRangeRestriction = .near
            }
            device.unlockForConfiguration()
        }
        self.device = device
    }
}

extension CameraService: AVCapturePhotoCaptureDelegate {
    func photoOutput(
        _ output: AVCapturePhotoOutput,
        didFinishProcessingPhoto photo: AVCapturePhoto,
        error: Error?
    ) {
        queue.async {
            let continuation = self.continuation
            self.continuation = nil
            if let data = photo.fileDataRepresentation(), error == nil {
                continuation?.resume(returning: data)
            } else {
                continuation?.resume(throwing: CameraError.captureFailed)
            }
        }
    }
}
