// Draws the app icon and the launch screen image: a white mast flying the red and white
// AP pennant, the app's own flag. Run from ios/:  swift Tools/make-icons.swift
import AppKit
import CoreGraphics

let navyTop = CGColor(red: 0x0b / 255, green: 0x2a / 255, blue: 0x4a / 255, alpha: 1)
let navyBottom = CGColor(red: 0x1d / 255, green: 0x4f / 255, blue: 0x9c / 255, alpha: 1)
let red = CGColor(red: 0xd7 / 255, green: 0x26 / 255, blue: 0x2e / 255, alpha: 1)
let white = CGColor(red: 1, green: 1, blue: 1, alpha: 1)

/// Draws in a 1024 x 1024 design space with y going down, scaled to `size`.
func render(size: Int, background: Bool, to path: String) {
    let space = CGColorSpace(name: CGColorSpace.sRGB)!
    let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0,
                        space: space, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.translateBy(x: 0, y: CGFloat(size))
    ctx.scaleBy(x: CGFloat(size) / 1024, y: -CGFloat(size) / 1024)

    if background {
        let gradient = CGGradient(colorsSpace: space, colors: [navyTop, navyBottom] as CFArray, locations: [0, 1])!
        ctx.drawLinearGradient(gradient, start: .init(x: 0, y: 0), end: .init(x: 0, y: 1024), options: [])
    }

    // Mast and its ball.
    ctx.setFillColor(white)
    ctx.addPath(CGPath(roundedRect: CGRect(x: 262, y: 176, width: 30, height: 690),
                       cornerWidth: 15, cornerHeight: 15, transform: nil))
    ctx.fillPath()
    ctx.fillEllipse(in: CGRect(x: 251, y: 146, width: 52, height: 52))

    // The AP pennant: hoist 320 high, tapering to the fly like the web and app flags (22/60, 38/60).
    let hoistX: CGFloat = 292, top: CGFloat = 214, hoist: CGFloat = 320, length: CGFloat = 520
    let pennant = CGMutablePath()
    pennant.addLines(between: [
        .init(x: hoistX, y: top),
        .init(x: hoistX + length, y: top + hoist * 22 / 60),
        .init(x: hoistX + length, y: top + hoist * 38 / 60),
        .init(x: hoistX, y: top + hoist),
    ])
    pennant.closeSubpath()
    ctx.saveGState()
    ctx.addPath(pennant)
    ctx.clip()
    let stripe = length / 5
    for i in 0..<5 {
        ctx.setFillColor(i % 2 == 0 ? red : white)
        ctx.fill(CGRect(x: hoistX + CGFloat(i) * stripe, y: top, width: stripe + 1, height: hoist))
    }
    ctx.restoreGState()

    let image = ctx.makeImage()!
    let rep = NSBitmapImageRep(cgImage: image)
    try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: path))
    print("wrote \(path)")
}

let assets = "Flagpole/Assets.xcassets"
render(size: 1024, background: true, to: "\(assets)/AppIcon.appiconset/AppIcon.png")
render(size: 600, background: false, to: "\(assets)/LaunchFlag.imageset/LaunchFlag@3x.png")
render(size: 400, background: false, to: "\(assets)/LaunchFlag.imageset/LaunchFlag@2x.png")
