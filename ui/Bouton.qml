import QtQuick
import QtQuick.Controls.Basic
// Bouton rond à icône
AbstractButton {
    id: b
    property string icone
    property int taille: 22
    property color teinte: hibiki.couleurs.onSurfaceVariant
    property bool plein: false
    property string aide
    implicitWidth: taille + 18; implicitHeight: taille + 18
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    Accessible.name: aide
    ToolTip.visible: hovered && aide !== ""; ToolTip.text: aide; ToolTip.delay: 600
    opacity: enabled ? 1 : 0.35
    background: Rectangle {
        radius: height / 2
        color: b.plein ? hibiki.couleurs.primary : hibiki.couleurs.onSurface
        opacity: b.plein ? (b.pressed ? 0.8 : 1) : b.pressed ? 0.16 : b.hovered ? 0.09 : 0
        border.width: b.visualFocus ? 2 : 0; border.color: hibiki.couleurs.tertiary
        Behavior on opacity { NumberAnimation { duration: 120 } }
    }
    contentItem: Icone { text: b.icone; taille: b.taille; color: b.plein ? hibiki.couleurs.onPrimary : b.teinte }
}
