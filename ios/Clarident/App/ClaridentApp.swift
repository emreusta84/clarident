import SwiftUI

@main
struct ClaridentApp: App {
    @State private var session = SessionStore(environment: .live())

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(session)
                .tint(Theme.brand)
                .environment(\.locale, Locale(identifier: "tr_TR"))
        }
    }
}

struct RootView: View {
    @Environment(SessionStore.self) private var session

    var body: some View {
        Group {
            switch session.phase {
            case .restoring:
                ProgressView("Clarident açılıyor…")
            case .signedOut:
                AuthView()
            case let .signedIn(user):
                switch user.role {
                case .patient: PatientHomeView(user: user)
                case .dentist: DentistHomeView(user: user)
                }
            }
        }
        .task { await session.restore() }
    }
}
