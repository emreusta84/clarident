import PhotosUI
import SwiftUI

struct CaptureView: View {
    @Environment(SessionStore.self) private var session
    @State private var model: CaptureViewModel?
    @State private var showingCamera = false
    @State private var pickedItem: PhotosPickerItem?

    var body: some View {
        NavigationStack {
            Group {
                if let model {
                    content(model)
                } else {
                    ProgressView()
                }
            }
            .navigationTitle("Ön değerlendirme")
            .background(Theme.background)
        }
        .task {
            if model == nil { model = CaptureViewModel(api: session.api) }
        }
    }

    private func content(_ model: CaptureViewModel) -> some View {
        @Bindable var model = model
        return ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                photoSection(model)
                demoSection(model)

                Card {
                    Text("Şikâyetiniz (isteğe bağlı)").font(.headline)
                    TextField(
                        "Ör. ön dişlerim çapraşık ve sararmış", text: $model.complaint, axis: .vertical
                    )
                    .lineLimit(2...4)
                }

                ForEach(model.qualityIssues, id: \.self) { issue in
                    ErrorBanner(message: issue.message)
                }
                if let message = model.errorMessage {
                    ErrorBanner(message: message)
                }

                Button {
                    Task { await model.analyze() }
                } label: {
                    if model.isAnalyzing {
                        HStack(spacing: 10) {
                            ProgressView().tint(.white)
                            Text("Analiz ediliyor…")
                        }
                    } else {
                        Text("Raporu oluştur")
                    }
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(!model.canAnalyze)

                DisclaimerView(
                    text: "Fotoğrafınız yalnızca analiz için kullanılır ve sunucuda saklanmaz. "
                        + "Sonuç bir teşhis değil, ön değerlendirmedir."
                )
            }
            .padding(16)
        }
        .navigationDestination(item: $model.report) { report in
            ReportView(report: report)
        }
        .fullScreenCover(isPresented: $showingCamera) {
            CameraCaptureView { data in
                if let jpeg = ImagePreparation.uploadJPEG(from: data) {
                    model.select(photo: jpeg)
                }
            }
        }
        .onChange(of: pickedItem) { _, item in
            guard let item else { return }
            Task {
                if let data = try? await item.loadTransferable(type: Data.self),
                   let jpeg = ImagePreparation.uploadJPEG(from: data) {
                    model.select(photo: jpeg)
                }
                pickedItem = nil
            }
        }
    }

    private func photoSection(_ model: CaptureViewModel) -> some View {
        Card {
            Text("Ağız içi fotoğrafı").font(.headline)
            if let selection = model.selection, let image = UIImage(data: selection.imageData) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFill()
                    .frame(height: 200)
                    .frame(maxWidth: .infinity)
                    .clipShape(RoundedRectangle(cornerRadius: 12))
                    .overlay(alignment: .topTrailing) {
                        Button {
                            model.clearSelection()
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                                .font(.title2)
                                .symbolRenderingMode(.palette)
                                .foregroundStyle(.white, .black.opacity(0.6))
                        }
                        .padding(8)
                        .accessibilityLabel("Fotoğrafı kaldır")
                    }
            } else {
                Text("Dişleriniz net görünecek şekilde, aydınlık bir ortamda çekin.")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
            HStack {
                Button {
                    showingCamera = true
                } label: {
                    Label("Fotoğraf çek", systemImage: "camera")
                        .frame(maxWidth: .infinity)
                }
                PhotosPicker(selection: $pickedItem, matching: .images) {
                    Label("Galeriden seç", systemImage: "photo")
                        .frame(maxWidth: .infinity)
                }
            }
            .buttonStyle(.bordered)
        }
    }

    private func demoSection(_ model: CaptureViewModel) -> some View {
        Card {
            Text("Ya da bir demo vaka seçin").font(.headline)
            Text("Görseller temsili illüstrasyondur.")
                .font(.caption)
                .foregroundStyle(.secondary)
            ForEach(DemoCase.all) { demo in
                let isSelected = model.selection?.source == .demo(demo)
                Button {
                    model.select(demo: demo, imageData: demo.imageURL.flatMap { try? Data(contentsOf: $0) })
                } label: {
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(demo.title).font(.subheadline.weight(.semibold))
                            Text(demo.subtitle).font(.caption).foregroundStyle(.secondary)
                        }
                        Spacer()
                        Image(systemName: isSelected ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(isSelected ? Theme.brand : Color.secondary)
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                if demo != DemoCase.all.last { Divider() }
            }
        }
    }
}
