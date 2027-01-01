import SwiftUI

struct CameraCaptureView: View {
    let onCapture: (Data) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var camera = CameraService()
    @State private var errorMessage: String?
    @State private var torchOn = false
    @State private var isCapturing = false

    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()

            if let errorMessage {
                VStack(spacing: 16) {
                    Image(systemName: "camera.fill").font(.largeTitle)
                    Text(errorMessage).multilineTextAlignment(.center)
                    Button("Kapat") { dismiss() }.buttonStyle(.borderedProminent)
                }
                .foregroundStyle(.white)
                .padding(32)
            } else {
                CameraPreview(session: camera.session).ignoresSafeArea()
                guide
                controls
            }
        }
        .task {
            do {
                try await camera.start()
            } catch {
                errorMessage = error.userMessage
            }
        }
        .onDisappear {
            camera.setTorch(false)
            camera.stop()
        }
    }

    private var guide: some View {
        VStack(spacing: 12) {
            Ellipse()
                .strokeBorder(.white.opacity(0.85), style: StrokeStyle(lineWidth: 3, dash: [10, 8]))
                .frame(width: 300, height: 200)
            Text("Dişlerinizi çerçevenin içine alın")
                .font(.subheadline.weight(.medium))
                .foregroundStyle(.white)
                .padding(.horizontal, 12)
                .padding(.vertical, 6)
                .background(.black.opacity(0.5), in: Capsule())
        }
    }

    private var controls: some View {
        VStack {
            HStack {
                Button("Vazgeç") { dismiss() }
                Spacer()
                Button {
                    torchOn.toggle()
                    camera.setTorch(torchOn)
                } label: {
                    Image(systemName: torchOn ? "bolt.fill" : "bolt.slash.fill")
                }
                .accessibilityLabel("Flaş")
            }
            .font(.headline)
            .foregroundStyle(.white)
            .padding(20)

            Spacer()

            Button {
                Task { await capture() }
            } label: {
                Circle()
                    .fill(.white)
                    .frame(width: 72, height: 72)
                    .overlay(Circle().stroke(.white.opacity(0.5), lineWidth: 6).padding(-8))
            }
            .disabled(isCapturing)
            .accessibilityLabel("Fotoğraf çek")
            .padding(.bottom, 36)
        }
    }

    private func capture() async {
        isCapturing = true
        defer { isCapturing = false }
        do {
            onCapture(try await camera.capturePhoto())
            dismiss()
        } catch {
            errorMessage = error.userMessage
        }
    }
}
