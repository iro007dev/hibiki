import QtQuick
// Petites barres qui sautent pendant la lecture. Animé par à-coups, comme un dessin animé : presque gratuit en calcul.
Row {
    id: e
    property var h: [0.5, 0.9, 0.35, 0.7]
    spacing: 2; height: 18
    Timer {
        interval: 150; repeat: true; running: hibiki.joue && e.visible && Qt.application.state === Qt.ApplicationActive
        onTriggered: e.h = e.h.map(() => 0.2 + Math.random() * 0.8)
    }
    Repeater {
        model: 4
        Rectangle {
            required property int index
            width: 4; height: Math.round(e.height * (hibiki.joue ? e.h[index] : 0.2)); y: e.height - height; color: hibiki.couleurs.primary
        }
    }
}
