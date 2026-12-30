import QtQuick
// Cases de manga coupées en diagonale : un bandeau en japonais, puis des pochettes.
Item {
    id: p
    property string signe
    property var images: []
    property real bandeau: 74
    property color fondSigne: hibiki.couleurs.primary
    property color encre: hibiki.couleurs.onPrimary
    readonly property real pente: 0.21
    readonly property int nombre: Math.min(images.length, Math.max(0, Math.floor((width - bandeau) / 104)))
    readonly property real large: nombre ? (width - bandeau - 6) / nombre : 0
    clip: true
    component Case: Item {
        id: k
        default property alias contenu: droit.data
        height: p.height; clip: true
        transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -p.pente, 0, p.pente * p.height, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1) }
        Item {
            id: droit
            width: k.width + p.pente * p.height; height: k.height
            transform: Matrix4x4 { matrix: Qt.matrix4x4(1, p.pente, 0, -p.pente * p.height, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1) }
        }
    }
    Repeater {
        model: p.nombre
        Case {
            required property int index
            x: p.bandeau + 6 + index * p.large; width: p.large - 6 + (index === p.nombre - 1 ? 6 : 0)
            Rectangle { anchors.fill: parent; color: hibiki.couleurs.surfaceContainerHighest }
            Image { anchors.fill: parent; source: p.images[index]; asynchronous: true; fillMode: Image.PreserveAspectCrop; sourceSize.height: 420; mipmap: true }
        }
    }
    Case {
        x: p.nombre ? 0 : p.width - p.bandeau - 40; width: p.nombre ? p.bandeau : p.bandeau + 60
        Rectangle { anchors.fill: parent; color: p.fondSigne }
        Vertical { encre: p.encre; x: p.pente * p.height / 2 + (p.bandeau - width) / 2; anchors.verticalCenter: parent.verticalCenter; texte: p.signe; taille: Math.min(44, p.height * 0.84 / Math.max(2, p.signe.length)) ; hauteurMax: p.height }
    }
}
