import QtQuick
import QtQuick.Controls.Basic
// Barre toujours visible dès que la liste dépasse, à attraper à la souris
ScrollBar {
    id: b
    policy: size < 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
    implicitWidth: 14; padding: 3; minimumSize: 0.08; hoverEnabled: true
    background: Rectangle { radius: 7; color: hibiki.couleurs.onSurface; opacity: b.hovered || b.pressed ? 0.1 : 0.05 }
    contentItem: Rectangle {
        implicitWidth: 8; radius: 4
        color: b.pressed || b.hovered ? hibiki.couleurs.primary : hibiki.couleurs.outline
        Behavior on color { ColorAnimation { duration: 120 } }
    }
}
