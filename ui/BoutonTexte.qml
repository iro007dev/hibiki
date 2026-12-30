import QtQuick
import QtQuick.Controls.Basic
AbstractButton {
    id: b
    property string icone
    property bool plein: false
    implicitHeight: 38; implicitWidth: contenu.implicitWidth + 36
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    opacity: enabled ? 1 : 0.4
    background: Biais {
        color: b.plein ? hibiki.couleurs.primary : b.hovered ? hibiki.couleurs.surfaceContainerHighest : hibiki.couleurs.surfaceContainerHigh
        opacity: b.pressed ? 0.75 : b.plein && b.hovered ? 0.88 : 1
        border.width: b.visualFocus ? 2 : b.plein ? 0 : 1; border.color: b.visualFocus ? hibiki.couleurs.tertiary : hibiki.couleurs.outlineVariant
    }
    contentItem: Item {
        Row {
            id: contenu
            anchors.centerIn: parent; spacing: 8
            Icone { visible: b.icone !== ""; text: b.icone; taille: 19; color: lib.color; anchors.verticalCenter: parent.verticalCenter }
            Text { id: lib; text: b.text; font.pixelSize: 14; font.weight: Font.DemiBold
                   color: b.plein ? hibiki.couleurs.onPrimary : hibiki.couleurs.onSurface; anchors.verticalCenter: parent.verticalCenter }
        }
    }
}
