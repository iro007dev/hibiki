import QtQuick
// Rectangle penché comme une case de manga
Rectangle {
    id: r
    property real pente: 0.21
    radius: 2; antialiasing: true
    transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -r.pente, 0, r.pente * r.height / 2, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1) }
}
