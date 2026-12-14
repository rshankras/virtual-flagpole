import SwiftUI

// Flags drawn as paths, in the same coordinates and colours as the web page's SVG
// (flagpole/templatetags/flags.py): square flags 90 x 60, pennants 150 x 60.
// They are decoration only: the signal's name and meaning are always shown as text.

public struct FlagPart: Sendable {
    public var path: Path
    public var color: Color
}

public enum FlagGeometry {
    static let red = Color(red: 0xd7 / 255, green: 0x26 / 255, blue: 0x2e / 255)
    static let white = Color.white
    static let blue = Color(red: 0x1d / 255, green: 0x4f / 255, blue: 0x9c / 255)
    static let yellow = Color(red: 0xf7 / 255, green: 0xc6 / 255, blue: 0x00 / 255)
    static let black = Color(red: 0x11 / 255, green: 0x11 / 255, blue: 0x11 / 255)
    static let blank = Color(red: 0xe2 / 255, green: 0xe8 / 255, blue: 0xf0 / 255)
    public static let outline = Color(red: 0x33 / 255, green: 0x41 / 255, blue: 0x55 / 255)

    public static let knownFlags: Set<String> = ["AP", "NUM", "A", "N", "L", "Y"]

    public static func size(for code: String) -> CGSize {
        isPennant(code) ? CGSize(width: 150, height: 60) : CGSize(width: 90, height: 60)
    }

    static func isPennant(_ code: String) -> Bool { code == "AP" || code == "NUM" }

    public static func outline(for code: String) -> Path {
        Path { p in
            switch code {
            case "AP", "NUM":
                p.addLines([.init(x: 0, y: 0), .init(x: 150, y: 22), .init(x: 150, y: 38), .init(x: 0, y: 60)])
            case "A":
                p.addLines([.init(x: 0, y: 0), .init(x: 90, y: 0), .init(x: 62, y: 30),
                            .init(x: 90, y: 60), .init(x: 0, y: 60)])
            default:
                p.addRect(CGRect(x: 0, y: 0, width: 90, height: 60))
            }
            p.closeSubpath()
        }
    }

    private static func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ c: Color) -> FlagPart {
        FlagPart(path: Path(CGRect(x: x, y: y, width: w, height: h)), color: c)
    }

    private static func vstripes(_ width: CGFloat, _ colors: [Color]) -> [FlagPart] {
        let step = width / CGFloat(colors.count)
        return colors.enumerated().map { i, c in rect(CGFloat(i) * step, 0, step + 0.5, 60, c) }
    }

    private static func circle(_ bg: Color, _ fg: Color) -> [FlagPart] {
        [rect(0, 0, 150, 60, bg),
         FlagPart(path: Path(ellipseIn: CGRect(x: 24, y: 16, width: 28, height: 28)), color: fg)]
    }

    private static func cross(_ bg: Color, _ fg: Color) -> [FlagPart] {
        [rect(0, 0, 150, 60, bg), rect(31, 0, 14, 60, fg), rect(0, 23, 150, 14, fg)]
    }

    static func numeral(_ n: Int?) -> [FlagPart] {
        switch n {
        case 1: circle(white, red)
        case 2: circle(blue, white)
        case 3: vstripes(150, [red, white, blue])
        case 4: cross(red, white)
        case 5: vstripes(150, [yellow, blue])
        case 6: [rect(0, 0, 150, 30, black), rect(0, 30, 150, 30, white)]
        case 7: [rect(0, 0, 150, 30, yellow), rect(0, 30, 150, 30, red)]
        case 8: cross(white, red)
        case 9: [rect(0, 0, 75, 30, white), rect(75, 0, 75, 30, black),
                 rect(0, 30, 75, 30, red), rect(75, 30, 75, 30, yellow)]
        default: [rect(0, 0, 150, 60, blank)]  // Number not chosen: a blank pennant.
        }
    }

    public static func parts(for code: String, number: Int?) -> [FlagPart] {
        switch code {
        case "AP":
            return vstripes(150, [red, white, red, white, red])
        case "NUM":
            return numeral(number)
        case "A":
            return [rect(0, 0, 45, 60, white), rect(45, 0, 45, 60, blue)]
        case "N":
            return (0..<16).map { i in
                let row = i / 4, col = i % 4
                return rect(CGFloat(col) * 22.5, CGFloat(row) * 15, 23, 15.5, (row + col) % 2 == 0 ? blue : white)
            }
        case "L":
            return [rect(0, 0, 45, 30, yellow), rect(45, 0, 45, 30, black),
                    rect(0, 30, 45, 30, black), rect(45, 30, 45, 30, yellow)]
        case "Y":
            // Diagonal red stripes on yellow, as the SVG's rotate(-45 45 30).
            let turn = CGAffineTransform(translationX: 45, y: 30).rotated(by: -.pi / 4).translatedBy(x: -45, y: -30)
            let stripes = stride(from: -60, to: 150, by: 18).map { x in
                FlagPart(path: Path(CGRect(x: CGFloat(x), y: -60, width: 9, height: 200)).applying(turn), color: red)
            }
            return [rect(0, 0, 90, 60, yellow)] + stripes
        default:
            return [rect(0, 0, 90, 60, blank)]
        }
    }
}

/// One flag, scaled to whatever height it is given; the width follows its shape.
public struct FlagView: View {
    let code: String
    let number: Int?

    public init(code: String, number: Int?) {
        self.code = code
        self.number = number
    }

    public var body: some View {
        let size = FlagGeometry.size(for: code)
        GeometryReader { geo in
            let scale = CGAffineTransform(scaleX: geo.size.width / size.width, y: geo.size.height / size.height)
            let outline = FlagGeometry.outline(for: code).applying(scale)
            ZStack(alignment: .topLeading) {
                ForEach(Array(FlagGeometry.parts(for: code, number: number).enumerated()), id: \.offset) { _, part in
                    part.path.applying(scale).fill(part.color)
                }
                if code == "NUM" && !(1...9).contains(number ?? 0) {
                    Text("n")
                        .font(.system(size: geo.size.height * 0.5, weight: .bold))
                        .foregroundStyle(FlagGeometry.outline)
                        .position(x: geo.size.width * 0.27, y: geo.size.height * 0.5)
                }
            }
            .clipShape(outline)
            .overlay(outline.stroke(FlagGeometry.outline, lineWidth: max(1, geo.size.height / 40)))
        }
        .aspectRatio(size.width / size.height, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

/// A board for an event message, dashed so it never looks like a flag.
public struct MessageBoard: View {
    let text: String
    let orange: Bool

    public var body: some View {
        GeometryReader { geo in
            RoundedRectangle(cornerRadius: geo.size.height * 0.15)
                .fill(orange ? Color.orange : Color(white: 0.17))
                .overlay(
                    RoundedRectangle(cornerRadius: geo.size.height * 0.15)
                        .strokeBorder(orange ? Color.orange.opacity(0.4) : Color.gray,
                                      style: StrokeStyle(lineWidth: max(1.5, geo.size.height / 16), dash: [4, 3]))
                )
                .overlay(
                    Text(text)
                        .font(.system(size: geo.size.height * 0.32, weight: .black))
                        .foregroundStyle(.white)
                        .multilineTextAlignment(.center)
                        .minimumScaleFactor(0.4)
                        .padding(geo.size.height * 0.08)
                )
        }
        .aspectRatio(1.6, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

/// A signal's flags top to bottom, or its message board. `height` is one flag's height.
public struct SignalFlags: View {
    let code: String
    let kind: String
    let flags: [String]
    let number: Int?
    let height: CGFloat

    public init(code: String, kind: String, flags: [String], number: Int?, height: CGFloat) {
        self.code = code
        self.kind = kind
        self.flags = flags
        self.number = number
        self.height = height
    }

    public init(_ signal: FlyingSignal, height: CGFloat) {
        self.init(code: signal.code, kind: signal.kind, flags: signal.flags, number: signal.number, height: height)
    }

    public init(_ item: LogItem, height: CGFloat) {
        self.init(code: item.code, kind: item.kind, flags: item.flags,
                  number: item.number, height: height)
    }

    public static func boardText(code: String, number: Int?) -> String {
        switch code {
        case "NEXT_FLIGHT": "Flight \(number.map(String.init) ?? "n")"
        case "RESUMES": "Racing soon"
        default: "Message"
        }
    }

    public var body: some View {
        if kind == "message" {
            MessageBoard(text: Self.boardText(code: code, number: number), orange: code == "RESUMES")
                .frame(height: height)
        } else {
            VStack(alignment: .leading, spacing: height * 0.12) {
                ForEach(Array(flags.enumerated()), id: \.offset) { _, flag in
                    FlagView(code: flag, number: number).frame(height: height)
                }
            }
        }
    }
}
