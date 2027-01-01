import SwiftUI

struct DentistHomeView: View {
    let user: User

    var body: some View {
        TabView {
            LeadsView()
                .tabItem { Label("Talepler", systemImage: "tray.full") }
            ClinicProfileView(user: user)
                .tabItem { Label("Klinik", systemImage: "cross.case") }
        }
    }
}
