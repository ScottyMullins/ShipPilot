import SwiftUI

struct AccountPanel: View {
    @ObservedObject var model: DemoModel
    @Environment(\.texts) private var texts
    @State private var name = ""
    @State private var secret = ""
    @State private var next = ""
    @State private var confirmation = ""

    var body: some View {
        Panel {
            if let user = model.online.user {
                FlowLayout(spreads: true) {
                    Text(user.username).font(.headline)
                    Button(texts(.signOut)) {
                        clearPasswords()
                        name = ""
                        model.signOut()
                    }.buttonStyle(QuietButtonStyle())
                }
                if user.must_change {
                    credentials(changing: true)
                } else if user.allows(.inspector) || user.allows(.reviewer) {
                    Picker(texts(.source), selection: $model.online.source) {
                        Text(texts(.simulation)).tag("SIM")
                        Text(texts(.desk)).tag("DESK")
                    }.pickerStyle(.segmented)
                } else { Text(texts(.noRole)) }
            } else {
                credentials(changing: false)
                Button(texts(.testSite)) { model.checkConnection() }
                    .buttonStyle(QuietButtonStyle()).accessibilityIdentifier("online.check")
                if model.online.connected { Text(texts(.connected)).foregroundStyle(Palette.teal) }
            }
        }
        .textFieldStyle(.roundedBorder)
        .onChange(of: model.online.user?.username) { _ in clearPasswords() }
    }

    @ViewBuilder
    private func credentials(changing: Bool) -> some View {
        if !changing {
            TextField(texts(.account), text: $name)
                .textContentType(.username).textInputAutocapitalization(.never).autocorrectionDisabled()
                .accessibilityIdentifier("online.username")
        }
        SecureField(texts(.passcode), text: $secret)
            .textContentType(.password).accessibilityIdentifier("online.password")
        if changing {
            SecureField(texts(.newPass), text: $next).textContentType(.newPassword)
            SecureField(texts(.confirmPass), text: $confirmation).textContentType(.newPassword)
        }
        let username = name.trimmingCharacters(in: .whitespacesAndNewlines)
        Button(texts(changing ? .changePass : .signIn)) {
            model.signIn(name: username, password: changing ? next : secret, current: changing ? secret : nil)
            clearPasswords()
        }
        .buttonStyle(MainButtonStyle())
        .disabled(secret.isEmpty || (changing ? next.isEmpty || next != confirmation || next == secret : username.isEmpty))
        .accessibilityIdentifier("online.submit")
    }

    private func clearPasswords() {
        secret = ""
        next = ""
        confirmation = ""
    }
}

struct OnlinePager: View {
    @ObservedObject var model: DemoModel
    @Environment(\.texts) private var texts

    var body: some View {
        let page = model.online.page
        FlowLayout(spreads: true) {
            Text(texts(model.state.role == .inspector ? .roleInspector : .roleReviewer)).font(.headline)
            Text(texts(model.online.source == "SIM" ? .simulation : .desk))
        }
        FlowLayout(spreads: true) {
            Button(texts(.previous)) { model.fetchPage(page - 1) }.disabled(page <= 1)
            Text("\(page) / \(max(1, (model.online.total - 1) / 20 + 1))")
            Button(texts(.next)) { model.fetchPage(page + 1) }.disabled(page * 20 >= model.online.total)
        }.buttonStyle(QuietButtonStyle())
    }
}

struct OnlineDetail: View {
    @ObservedObject var model: DemoModel
    let open: OpenCase
    @Environment(\.texts) private var texts
    var body: some View {
        FlowLayout(spreads: true) {
            Text(texts(model.online.source == "SIM" ? .simulation : .desk)).font(.headline)
            Text(open.record.stage).font(.caption.bold()).foregroundStyle(Palette.inkSoft)
        }
        if model.state.role == .reviewer && model.online.user?.advice == true {
            Panel {
                Button(texts(.readAI)) { model.showAdvice() }.buttonStyle(QuietButtonStyle())
                if let content = model.online.advice {
                    Text(content.isEmpty ? texts(.noAI) : content)
                    if !content.isEmpty { Text(texts(.assistOnly)).font(.footnote) }
                }
            }
        }
    }
}

struct OnlineStatus: View {
    @ObservedObject var model: DemoModel
    @Environment(\.texts) private var texts

    var body: some View {
        VStack(spacing: 8) {
            Text(texts(model.link.label) + "  ·  \(model.link.successful)/\(model.link.attempted)  ·  \(model.link.latency) ms")
                .font(.caption).accessibilityIdentifier("network.status")
            if model.online.storageIssue { Text(texts(.linkStorage)).foregroundStyle(Palette.brick) }
            else if model.online.recovered { Text(texts(.linkRecovered)) }
            if model.online.busy {
                ProgressView(texts(.working))
            } else if model.online.pending != nil {
                Text(texts(.uncertain))
                Button(texts(.tryAgain)) { model.retryChange() }.buttonStyle(MainButtonStyle())
            } else if let error = model.online.error {
                Text(texts(error.label)).foregroundStyle(Palette.brick)
            } else if model.online.signedOutLocally {
                Text(texts(.logoutError))
            }
        }
        .font(.subheadline)
        .padding(.horizontal, 16)
        .frame(maxWidth: .infinity)
        .background(Palette.paper)
        .accessibilityIdentifier("online.status")
    }
}

extension ServiceError {
    var label: TextKey {
        switch self {
        case .configuration: return .wrongSite
        case .unavailable: return .noService
        case .login: return .loginError
        case .locked: return .lockError
        case .password: return .passwordError
        case .expired: return .expiredError
        case .denied: return .noAccess
        case .conflict: return .staleError
        case .invalid: return .invalidError
        }
    }
}
