import QtQuick
import QtQuick.Effects
Item {
    id: p
    property string source
    property int rayon: 8
    Rectangle {
        anchors.fill: parent; radius: p.rayon; color: hibiki.couleurs.surfaceContainerHighest
        visible: img.status !== Image.Ready
        Icone { anchors.centerIn: parent; text: "music_note"; taille: Math.max(16, p.width * 0.4); color: hibiki.couleurs.outline }
    }
    Image {
        id: img
        anchors.fill: parent; source: p.source; asynchronous: true
        fillMode: Image.PreserveAspectCrop
        sourceSize.height: p.height * 1.5
        layer.enabled: true
        layer.effect: MultiEffect { maskEnabled: true; maskSource: masque; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
    }
    Item {
        id: masque
        anchors.fill: parent; layer.enabled: true; visible: false
        Rectangle { anchors.fill: parent; radius: p.rayon }
    }
}
