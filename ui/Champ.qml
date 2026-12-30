import QtQuick
import QtQuick.Controls.Basic
TextField {
    id: t
    property string icone: "search"
    implicitHeight: 44; leftPadding: 46; rightPadding: 40
    font.pixelSize: 15; selectByMouse: true
    color: hibiki.couleurs.onSurface; placeholderTextColor: hibiki.couleurs.outline
    selectionColor: hibiki.couleurs.primary; selectedTextColor: hibiki.couleurs.onPrimary
    background: Rectangle {
        radius: 3; color: hibiki.couleurs.surfaceContainerHigh
        border.width: t.activeFocus ? 2 : 0; border.color: hibiki.couleurs.primary
        Icone { x: 14; anchors.verticalCenter: parent.verticalCenter; text: t.icone; color: hibiki.couleurs.onSurfaceVariant }
    }
    Bouton {
        visible: t.text !== ""; icone: "close"; taille: 16; aide: "Effacer"
        anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter
        onClicked: { t.clear(); t.forceActiveFocus() }
    }
}
