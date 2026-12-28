// Dessine le logo en verre liquide : une bulle à moitié pleine. Changer de logo oblige à changer d'identifiant, voir installer.sh.
// swiftc logo.swift -o /tmp/logo && mkdir -p /tmp/logo.iconset && /tmp/logo /tmp/logo.iconset && iconutil -c icns /tmp/logo.iconset -o logo.icns
import AppKit
func c(_ h: Int, _ a: CGFloat = 1) -> NSColor { NSColor(srgbRed: CGFloat(h >> 16 & 255) / 255, green: CGFloat(h >> 8 & 255) / 255, blue: CGFloat(h & 255) / 255, alpha: a) }
let blanc = { (a: CGFloat) in c(0xffffff, a) }
var ech: CGFloat = 1  // les ombres de macOS ne suivent pas l'échelle du dessin
func isole(_ f: () -> Void) { NSGraphicsContext.saveGraphicsState(); f(); NSGraphicsContext.restoreGraphicsState() }
func ombre(_ couleur: NSColor, _ flou: CGFloat, _ x: CGFloat, _ y: CGFloat) { let s = NSShadow(); s.shadowColor = couleur; s.shadowBlurRadius = flou * ech; s.shadowOffset = NSSize(width: x * ech, height: y * ech); s.set() }
func interieure(_ p: NSBezierPath, _ couleur: NSColor, _ flou: CGFloat, _ x: CGFloat, _ y: CGFloat) {
    isole { p.addClip(); ombre(couleur, flou, x, y); let t = NSBezierPath(rect: NSRect(x: -600, y: -600, width: 2300, height: 2300)); t.append(p); t.windingRule = .evenOdd; NSColor.black.setFill(); t.fill() }
}
func contour(_ p: NSBezierPath, _ l: CGFloat, _ tons: [NSColor], _ angle: CGFloat) {
    isole { let q = p.cgPath.copy(strokingWithWidth: l * 2, lineCap: .round, lineJoin: .round, miterLimit: 4); p.addClip(); NSGraphicsContext.current!.cgContext.addPath(q); NSGraphicsContext.current!.cgContext.clip(); NSGradient(colors: tons)!.draw(in: p.bounds, angle: angle) }
}
/// Un récipient de verre rempli jusqu'à `niveau`.
func verre(_ p: NSBezierPath, niveau: CGFloat, phase: CGFloat, haut: NSColor, bas: NSColor, vitre: CGFloat, portee: NSColor) {
    let b = p.bounds
    isole { ombre(portee, 46, 0, -22); blanc(1).setFill()
        let hors = NSBezierPath(rect: NSRect(x: 0, y: 0, width: 1024, height: 1024)); hors.append(p); hors.windingRule = .evenOdd; hors.addClip(); p.fill() }
    isole {
        p.addClip()
        NSGradient(starting: blanc(vitre * 0.55), ending: blanc(vitre))!.draw(in: b, angle: 90)
        let y = b.minY + b.height * niveau, ampleur = min(26, b.width * 0.07)
        func vague(_ dy: CGFloat, _ ph: CGFloat) -> NSBezierPath {
            let v = NSBezierPath(); v.move(to: NSPoint(x: b.minX, y: b.minY))
            for x in stride(from: b.minX, through: b.maxX + 3, by: 3) { v.line(to: NSPoint(x: x, y: y + dy + ampleur * sin((x - b.minX) / b.width * 1.7 * .pi + ph))) }
            v.line(to: NSPoint(x: b.maxX + 3, y: b.minY)); v.close(); return v
        }
        haut.withAlphaComponent(0.4).setFill(); vague(ampleur * 0.7, phase + 2.4).fill()
        let eau = vague(0, phase)
        NSGradient(starting: bas, ending: haut)!.draw(in: eau, angle: 90)
        isole { eau.addClip(); blanc(0.75).setStroke(); eau.lineWidth = 9; eau.stroke() }
    }
    interieure(p, c(0x06304f, 0.28), 40, 0, 26)
    interieure(p, blanc(0.75), 30, 14, -16)
    contour(p, 9, [blanc(0.55), blanc(0.12), blanc(1)], 110)
}
func arrondi(_ x: CGFloat, _ y: CGFloat, _ l: CGFloat, _ h: CGFloat, _ r: CGFloat) -> NSBezierPath { NSBezierPath(roundedRect: NSRect(x: x, y: y, width: l, height: h), xRadius: r, yRadius: r) }

func logo() {
    let cadre = NSRect(x: 100, y: 100, width: 824, height: 824), fond = arrondi(100, 100, 824, 824, 186)
    fond.addClip()
    NSGradient(starting: c(0x0d4a78), ending: c(0x3b9ccb))!.draw(in: cadre, angle: 90)
    verre(NSBezierPath(ovalIn: NSRect(x: 232, y: 232, width: 560, height: 560)), niveau: 0.54, phase: 0.2, haut: blanc(0.98), bas: c(0xa9dcf2, 0.95), vitre: 0.26, portee: c(0x0a3557, 0.5))
    contour(fond, 7, [blanc(0.35), blanc(0.05), blanc(0.8)], 100)
}
func image(_ n: Int) -> Data {
    let b = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: n, pixelsHigh: n, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: b)
    ech = CGFloat(n) / 1024
    NSGraphicsContext.current!.cgContext.scaleBy(x: ech, y: ech)
    logo()
    return b.representation(using: .png, properties: [:])!
}
for n in [16, 32, 128, 256, 512] { for x in [1, 2] {
    try! image(n * x).write(to: URL(fileURLWithPath: "\(CommandLine.arguments[1])/icon_\(n)x\(n)\(x == 2 ? "@2x" : "").png"))
} }
