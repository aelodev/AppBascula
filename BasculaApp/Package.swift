// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "BasculaApp",
    platforms: [
        .iOS(.v16)
    ],
    products: [
        .library(
            name: "BasculaApp",
            type: .dynamic,
            targets: ["BasculaApp"]
        )
    ],
    dependencies: [],
    targets: [
        .target(
            name: "BasculaApp",
            dependencies: [],
            path: "Sources/BasculaApp",
            resources: [
                .process("../../Resources")
            ]
        )
    ]
)
