import SwiftUI

struct PatientHomeView: View {
    let user: User

    var body: some View {
        TabView {
            CaptureView()
                .tabItem { Label("Değerlendirme", systemImage: "camera.viewfinder") }
            ReportHistoryView()
                .tabItem { Label("Raporlarım", systemImage: "doc.text") }
            PatientProfileView(user: user)
                .tabItem { Label("Profil", systemImage: "person.crop.circle") }
        }
    }
}
