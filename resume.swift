// Le résumé posé sur le fond d'écran : le conseil, les deux quotas de Claude, les IA de relais et les sept derniers jours.
// Lit bureau.json (sans aucun nom de projet, car tout le monde voit un fond d'écran) à côté de lui. Un clic ouvre la page complète, un glisser le déplace.
import AppKit
import UserNotifications

struct Couleurs: Decodable { let clair, sombre: [String] }
struct Quota: Decodable { let id, ia, nom: String; let reste: Double; let revient, prevision: String?; let couleurs: Couleurs }
struct Jour: Decodable { let jour: String; let tokens, prix: Double }
struct Conseil: Decodable { let etat, texte: String }
struct Donnees: Decodable { let releve: String; let quotas: [Quota]; let conseil: Conseil?; let jours: [Jour]; let alertes: [[String]] }

let dossier = URL(fileURLWithPath: CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : Bundle.main.bundlePath)
let largeur: CGFloat = 480, marge: CGFloat = 22, ecart: CGFloat = 12
let hCuve: CGFloat = 172, hRelais: CGFloat = 84, hJours: CGFloat = 108

func couleur(_ hexa: String) -> NSColor {
    let n = Int(hexa.dropFirst(), radix: 16) ?? 0
    return NSColor(srgbRed: CGFloat(n >> 16 & 255) / 255, green: CGFloat(n >> 8 & 255) / 255, blue: CGFloat(n & 255) / 255, alpha: 1)
}

func heure(_ d: Date) -> String {
    let c = Calendar.current.dateComponents([.hour, .minute], from: d)
    return c.minute == 0 ? "\(c.hour!) h" : String(format: "%d h %02d", c.hour!, c.minute!)
}

func moment(_ iso: String?) -> String {
    guard let iso, let d = ISO8601DateFormatter().date(from: iso) else { return "Pas encore entamé" }
    if d < Date() { return "Rechargé" }
    if Calendar.current.isDateInToday(d) || d.timeIntervalSinceNow < 12 * 3600 { return "Recharge à " + heure(d) }
    let f = DateFormatter()
    f.locale = Locale(identifier: "fr_FR")
    f.dateFormat = d.timeIntervalSinceNow < 7 * 86400 ? "EEE" : "d MMM"  // au-delà, le jour seul serait ambigu
    return "Recharge \(f.string(from: d)) \(heure(d))"
}

final class Resume: NSView {
    var donnees: Donnees? { didSet { needsDisplay = true } }
    var iphone = "" { didSet { needsDisplay = true } }
    var alertes = "" { didSet { needsDisplay = true } }
    var depart: (souris: NSPoint, fenetre: NSPoint)?
    override var isFlipped: Bool { true }
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
    override func viewDidChangeEffectiveAppearance() { needsDisplay = true }
    override func isAccessibilityElement() -> Bool { true }
    override func accessibilityRole() -> NSAccessibility.Role? { .button }
    override func accessibilityLabel() -> String? { (donnees?.conseil?.texte ?? "Quotas IA") + " " + (donnees?.quotas.map { "\($0.nom) : \(Int($0.reste.rounded())) %." }.joined(separator: " ") ?? "") }
    override func accessibilityPerformPress() -> Bool { ouvrir(); return true }

    var sombre: Bool { effectiveAppearance.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua }
    func texte(_ s: String, _ taille: CGFloat, _ poids: NSFont.Weight, _ c: NSColor = .labelColor, serre: CGFloat = 0) -> NSAttributedString {
        let p = NSMutableParagraphStyle()
        p.lineBreakMode = .byWordWrapping
        return NSAttributedString(string: s, attributes: [.font: NSFont.systemFont(ofSize: taille, weight: poids), .foregroundColor: c, .kern: serre, .paragraphStyle: p])
    }
    var titre: NSAttributedString { texte(donnees.map { $0.quotas.isEmpty ? "Aucun quota lisible. Ouvre CodexBar et vérifie que tes IA y sont connectées." : $0.conseil?.texte ?? "Ce qu’il te reste" } ?? "Les chiffres arrivent.", 19, .semibold) }
    var hauteurTitre: CGFloat { ceil(titre.boundingRect(with: NSSize(width: largeur - 2 * marge, height: 200), options: .usesLineFragmentOrigin).height) }
    // Pas de place vide pour les IA que tu n'as pas
    var avecClaude: Bool { donnees?.quotas.contains { $0.ia == "Claude" } ?? false }
    var avecRelais: Bool { donnees?.quotas.contains { $0.ia != "Claude" } ?? false }
    var hauteurVoulue: CGFloat { marge + hauteurTitre + 16 + (avecClaude ? hCuve + ecart : 0) + (avecRelais ? hRelais + ecart : 0) + hJours + 12 + 15 + marge - 6 }

    func court(_ n: Double) -> String {
        let (v, u) = n >= 1e9 ? (n / 1e9, " Md") : n >= 1e6 ? (n / 1e6, " M") : n >= 1e3 ? (n / 1e3, " k") : (n, "")
        return v.formatted(.number.precision(.significantDigits(1...3)).locale(Locale(identifier: "fr_FR"))) + u
    }
    func dollars(_ n: Double) -> String { n.formatted(.number.precision(.fractionLength(n < 10 ? 2 : 0)).locale(Locale(identifier: "fr_FR"))) + " $" }

    func cuve(_ r: NSRect, rayon: CGFloat, _ q: Quota) {
        let forme = NSBezierPath(roundedRect: r, xRadius: rayon, yRadius: rayon)
        NSGraphicsContext.saveGraphicsState()
        forme.addClip()
        (sombre ? NSColor.black.withAlphaComponent(0.28) : NSColor.white.withAlphaComponent(0.45)).setFill()
        r.fill()
        if q.reste > 0 {
            let c = (sombre ? q.couleurs.sombre : q.couleurs.clair).map(couleur), surface = r.maxY - r.height * q.reste / 100
            let ampleur = q.reste > 97 || q.reste < 4 ? 0 : min(3, r.height * 0.03)
            func vague(_ phase: CGFloat) -> NSBezierPath {
                let v = NSBezierPath()
                v.move(to: NSPoint(x: r.minX, y: r.maxY))
                for x in stride(from: r.minX, through: r.maxX, by: 2) { v.line(to: NSPoint(x: x, y: surface + ampleur * sin((x - r.minX) * 0.045 + phase))) }
                v.line(to: NSPoint(x: r.maxX, y: r.maxY))
                v.close()
                return v
            }
            c[0].withAlphaComponent(0.45).setFill()
            vague(2.4).fill()
            NSGradient(starting: c[0], ending: c[1])?.draw(in: vague(0), angle: 90)
        }
        NSGraphicsContext.restoreGraphicsState()
        // l'arête de lumière du verre
        NSColor.white.withAlphaComponent(sombre ? 0.22 : 0.75).setStroke()
        let arete = NSBezierPath(roundedRect: r.insetBy(dx: 0.5, dy: 0.5), xRadius: rayon - 0.5, yRadius: rayon - 0.5)
        arete.lineWidth = 1
        arete.stroke()
    }

    override func draw(_ dirtyRect: NSRect) {
        let l = largeur - 2 * marge
        titre.draw(with: NSRect(x: marge, y: marge, width: l, height: hauteurTitre), options: .usesLineFragmentOrigin)
        guard let d = donnees else { return }
        var y = marge + hauteurTitre + 16
        for (i, q) in d.quotas.filter({ $0.ia == "Claude" }).enumerated() {
            let r = NSRect(x: marge + CGFloat(i) * (l + ecart) / 2, y: y, width: (l - ecart) / 2, height: hCuve)
            cuve(r, rayon: 30, q)
            texte(q.nom.replacingOccurrences(of: ", ", with: " "), 15, .semibold).draw(at: NSPoint(x: r.minX + 17, y: r.minY + 14))
            let n = texte(String(Int(q.reste.rounded())), 68, .bold, serre: -3)
            n.draw(at: NSPoint(x: r.minX + 14, y: r.minY + 37))
            texte("%", 28, .semibold).draw(at: NSPoint(x: r.minX + 16 + n.size().width, y: r.minY + 72))
            texte(moment(q.revient), 13, .medium).draw(at: NSPoint(x: r.minX + 17, y: r.maxY - 49))
            // « À ce rythme, vide jeudi vers 22 h » ne tient pas en entier : la version courte dit la même chose
            let suite = q.prevision.map { $0.contains("tiens") ? "Tiendra jusque-là" : $0.replacingOccurrences(of: "À ce rythme, vide", with: "Sera vide") } ?? (q.reste < 1 ? "Vide" : "Trop tôt pour prévoir")
            texte(suite, 13, .medium).draw(at: NSPoint(x: r.minX + 17, y: r.maxY - 30))
        }
        if avecClaude { y += hCuve + ecart }
        // Une tuile par IA de relais, avec son quota le plus bas
        var relais: [(nom: String, q: Quota)] = []
        for q in d.quotas where q.ia != "Claude" {
            let nom = q.nom.components(separatedBy: ", ")[0]
            if let i = relais.firstIndex(where: { $0.nom == nom }) { if q.reste < relais[i].q.reste { relais[i].q = q } } else { relais.append((nom, q)) }
        }
        for (i, x) in relais.enumerated() {
            let n = CGFloat(relais.count), w = (l - 10 * (n - 1)) / n, r = NSRect(x: marge + CGFloat(i) * (w + 10), y: y, width: w, height: hRelais)
            cuve(r, rayon: 22, x.q)
            texte(x.nom == "Claude dans Antigravity" ? "Antigravity" : x.nom, 13, .semibold).draw(at: NSPoint(x: r.minX + 14, y: r.minY + 10))
            texte("\(Int(x.q.reste.rounded())) %", 25, .bold, serre: -0.6).draw(at: NSPoint(x: r.minX + 14, y: r.minY + 26))
            texte(moment(x.q.revient), 11.5, .medium).draw(at: NSPoint(x: r.minX + 14, y: r.maxY - 25))
        }
        if avecRelais { y += hRelais + ecart }
        semaine(NSRect(x: marge, y: y, width: l, height: hJours), d.jours)
        y += hJours + 12
        if let releve = ISO8601DateFormatter().date(from: d.releve) {
            let vieux = releve.timeIntervalSinceNow < -1800
            texte("Relevé à \(heure(releve))\(vieux ? ", à rafraîchir" : "")\(iphone)\(alertes)", 12, .medium, vieux || !(iphone + alertes).isEmpty ? .systemOrange : .secondaryLabelColor).draw(at: NSPoint(x: marge, y: y))
            let clic = texte("Clique pour tout voir", 12, .medium, .secondaryLabelColor)
            clic.draw(at: NSPoint(x: largeur - marge - clic.size().width, y: y))
        }
    }

    /// Ce que l'utilisation aurait coûté avec l'API : aujourd'hui, sept jours, et une barre par jour.
    func semaine(_ r: NSRect, _ jours: [Jour]) {
        (sombre ? NSColor.black.withAlphaComponent(0.28) : NSColor.white.withAlphaComponent(0.45)).setFill()
        NSBezierPath(roundedRect: r, xRadius: 26, yRadius: 26).fill()
        for (i, (mot, liste)) in [("Aujourd’hui", Array(jours.suffix(1))), ("7 jours", jours)].enumerated() {
            let x = r.minX + 17 + CGFloat(i) * 112
            texte(mot, 13, .semibold).draw(at: NSPoint(x: x, y: r.minY + 13))
            texte(dollars(liste.reduce(0) { $0 + $1.prix }), 25, .bold, serre: -0.6).draw(at: NSPoint(x: x, y: r.minY + 30))
            texte(court(liste.reduce(0) { $0 + $1.tokens }) + " tokens", 12, .medium).draw(at: NSPoint(x: x, y: r.minY + 62))
        }
        texte("Prix équivalent API", 11, .medium, .secondaryLabelColor).draw(at: NSPoint(x: r.minX + 17, y: r.maxY - 24))
        let lecteur = DateFormatter()
        lecteur.dateFormat = "yyyy-MM-dd"
        let haut = max(jours.map(\.prix).max() ?? 0, 0.01), debut = r.minX + 246, pas = (r.maxX - 16 - debut) / CGFloat(max(jours.count, 1)), base = r.maxY - 28
        for (i, j) in jours.enumerated() {
            let h = max(j.prix > 0 ? 3 : 1.5, 62 * j.prix / haut), aujourdhui = i == jours.count - 1
            let barre = NSRect(x: debut + CGFloat(i) * pas + 3, y: base - h, width: pas - 6, height: h)
            couleur(sombre ? "#5fa8f5" : "#257de0").withAlphaComponent(aujourdhui ? 1 : 0.5).setFill()
            NSBezierPath(roundedRect: barre, xRadius: min(5, h / 2), yRadius: min(5, h / 2)).fill()
            guard let date = lecteur.date(from: j.jour) else { continue }
            let lettre = texte(["D", "L", "M", "M", "J", "V", "S"][Calendar.current.component(.weekday, from: date) - 1], 11, aujourdhui ? .bold : .medium, aujourdhui ? .labelColor : .secondaryLabelColor)
            lettre.draw(at: NSPoint(x: barre.midX - lettre.size().width / 2, y: base + 5))
        }
    }

    func ouvrir() { NSWorkspace.shared.open(dossier.appendingPathComponent("index.html")) }
    override func mouseDown(with event: NSEvent) { depart = (NSEvent.mouseLocation, window!.frame.origin) }
    override func mouseDragged(with event: NSEvent) {
        guard let d = depart else { return }
        let s = NSEvent.mouseLocation
        window!.setFrameOrigin(NSPoint(x: d.fenetre.x + s.x - d.souris.x, y: d.fenetre.y + s.y - d.souris.y))
    }
    override func mouseUp(with event: NSEvent) {
        guard let d = depart, let f = window?.frame else { return }
        if hypot(f.minX - d.fenetre.x, f.minY - d.fenetre.y) < 4 { window!.setFrameOrigin(d.fenetre); ouvrir() } else { UserDefaults.standard.set([f.minX, f.maxY], forKey: "place") }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let resume = Resume(frame: NSRect(x: 0, y: 0, width: largeur, height: 300))
let fenetre = NSPanel(contentRect: resume.frame, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
fenetre.isOpaque = false
fenetre.backgroundColor = .clear
fenetre.hasShadow = true
fenetre.hidesOnDeactivate = false
fenetre.isReleasedWhenClosed = false
// Juste au-dessus des icônes du Bureau, sous toutes les fenêtres
fenetre.level = NSWindow.Level(rawValue: Int(CGWindowLevelForKey(.desktopIconWindow)) + 1)
fenetre.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle]

// Le vrai verre de macOS 26 et suivants. Les outils installés sont plus anciens et ne le connaissent pas : on le demande par son nom.
let verre: NSView
if let Verre = NSClassFromString("NSGlassEffectView") as? NSView.Type {
    verre = Verre.init(frame: resume.frame)
    verre.setValue(34, forKey: "cornerRadius")
    verre.setValue(resume, forKey: "contentView")
} else {
    let v = NSVisualEffectView(frame: resume.frame)
    v.material = .hudWindow
    v.state = .active
    v.wantsLayer = true
    v.layer?.cornerRadius = 34
    v.layer?.masksToBounds = true
    v.addSubview(resume)
    verre = v
}
resume.autoresizingMask = [.width, .height]
fenetre.contentView = verre

var lu: Date?
func relire() {
    let f = dossier.appendingPathComponent("bureau.json")
    let date = (try? FileManager.default.attributesOfItem(atPath: f.path))?[.modificationDate] as? Date
    if let date, date != lu, let d = try? JSONDecoder().decode(Donnees.self, from: Data(contentsOf: f)) { lu = date; resume.donnees = d; deposer(); alerter(d) }
    resume.needsDisplay = true  // l'heure du relevé peut devenir trop vieille sans nouveau fichier
    placer()
}

// iCloud porte le bloc et ses chiffres jusqu'à l'iPhone. C'est cette application qui copie, et pas le collecteur :
// macOS interdit au Python d'Apple de demander l'accès à iCloud, et refuse sans rien dire.
func deposer() {
    let nuage = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Mobile Documents/iCloud~dk~simonbs~Scriptable/Documents")
    guard FileManager.default.fileExists(atPath: nuage.path) else { return }  // Scriptable pas encore installé
    DispatchQueue.global(qos: .utility).async {  // la question de macOS peut attendre longtemps sa réponse
        var souci = ""
        do {
            for (source, copie) in [("iphone.json", "quotas.json"), ("Quotas IA.js", "Quotas IA.js")] {
                let neuf = try Data(contentsOf: dossier.appendingPathComponent(source)), but = nuage.appendingPathComponent(copie)
                if (try? Data(contentsOf: but)) != neuf { try neuf.write(to: but, options: .atomic) }
            }
        } catch { souci = ". iPhone : accès à iCloud refusé" }
        DispatchQueue.main.async { resume.iphone = souci }
    }
}

// Les alertes partent au nom de cette application : envoyées par un outil d'Apple, macOS les avalait sans rien dire.
final class Alertes: NSObject, UNUserNotificationCenterDelegate {
    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification) async -> UNNotificationPresentationOptions { [.banner, .list, .sound] }
    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse) async { await MainActor.run { resume.ouvrir() } }
}
let delegue = Alertes()

func alerter(_ d: Donnees) {
    guard Bundle.main.bundleIdentifier != nil else { return }
    let centre = UNUserNotificationCenter.current()
    centre.delegate = delegue
    // Redemandé à chaque relevé : macOS ne pose la question qu'une fois, puis répond selon le réglage du moment.
    // Les alertes attendent la réponse : envoyées avant l'accord, elles seraient perdues.
    centre.requestAuthorization(options: [.alert, .sound]) { accord, erreur in
        if let erreur { FileHandle.standardError.write(Data("alertes : \(erreur)\n".utf8)) }
        DispatchQueue.main.async {
            resume.alertes = accord ? "" : ". Alertes bloquées par macOS"
            // une application relancée relit le même fichier : une alerte ne part qu'une fois par relevé
            guard accord, UserDefaults.standard.string(forKey: "alerte") != d.releve else { return }
            UserDefaults.standard.set(d.releve, forKey: "alerte")
            for a in d.alertes where a.count == 2 {
                let c = UNMutableNotificationContent()
                c.title = a[0]
                c.body = a[1]
                c.sound = .default
                // nom unique : sinon macOS met à jour l'ancienne alerte en silence, sans bannière
                centre.add(UNNotificationRequest(identifier: d.releve + a[0], content: c, trigger: nil)) { if let e = $0 { FileHandle.standardError.write(Data("alerte non envoyée : \(e)\n".utf8)) } }
            }
        }
    }
}

func placer() {
    guard let ecran = (NSScreen.screens.first ?? NSScreen.main)?.visibleFrame else { return }
    let h = resume.hauteurVoulue
    let garde = UserDefaults.standard.array(forKey: "place") as? [CGFloat]
    var coin = NSPoint(x: garde?[0] ?? ecran.minX + 24, y: garde?[1] ?? ecran.maxY - 24)
    // un écran débranché ne doit pas emporter le résumé avec lui
    if !NSScreen.screens.contains(where: { $0.frame.insetBy(dx: -1, dy: -1).contains(NSPoint(x: coin.x + largeur / 2, y: coin.y - 40)) }) { coin = NSPoint(x: ecran.minX + 24, y: ecran.maxY - 24) }
    // en entier sur son écran, même posé tout en bas
    if let e = NSScreen.screens.first(where: { $0.frame.contains(NSPoint(x: coin.x + largeur / 2, y: coin.y - 40)) })?.visibleFrame {
        coin = NSPoint(x: min(max(coin.x, e.minX), e.maxX - largeur), y: max(min(coin.y, e.maxY), e.minY + h))
    }
    let cadre = NSRect(x: coin.x, y: coin.y - h, width: largeur, height: h)
    if resume.depart == nil || NSEvent.pressedMouseButtons == 0, fenetre.frame != cadre { fenetre.setFrame(cadre, display: true) }
}

relire()
fenetre.orderFrontRegardless()
let minuterie = Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { _ in relire() }
minuterie.tolerance = 10
NotificationCenter.default.addObserver(forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main) { _ in placer() }
app.run()
