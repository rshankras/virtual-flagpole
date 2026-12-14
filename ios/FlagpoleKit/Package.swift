// swift-tools-version: 6.0
import PackageDescription

// Shared by the app and the Lock Screen extension, so both show the same flags and words.
let package = Package(
    name: "FlagpoleKit",
    platforms: [.iOS(.v18), .macOS(.v15)],
    products: [
        .library(name: "FlagpoleKit", targets: ["FlagpoleKit"])
    ],
    targets: [
        .target(name: "FlagpoleKit"),
        .testTarget(name: "FlagpoleKitTests", dependencies: ["FlagpoleKit"], resources: [.copy("Fixtures")]),
    ]
)
