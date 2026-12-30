import QtQuick
import QtQuick.Layouts
// Une ligne de morceau : numéro, pochette, titre, artiste, puis ce que la page ajoute à droite.
Item {
    id: r
    property string image
    property string titre
    property string sous
    property int numero: 0
    property int duree: 0
    property bool active: false
    property bool cliquable: true
    default property alias droite: fin.data
    readonly property bool survol: hh.hovered
    signal choisi
    signal clicDroit
    height: 62
    HoverHandler { id: hh }
    Biais {
        anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8; anchors.topMargin: 2; anchors.bottomMargin: 2
        color: r.active ? hibiki.couleurs.primary : hibiki.couleurs.onSurface
        opacity: r.active ? 0.16 : r.survol ? 0.07 : 0
    }
    Biais { visible: r.active; x: 8; y: 2; width: 5; height: parent.height - 4; color: hibiki.couleurs.primary }
    MouseArea { anchors.fill: parent; enabled: r.cliquable; cursorShape: r.cliquable ? Qt.PointingHandCursor : Qt.ArrowCursor; acceptedButtons: Qt.LeftButton | Qt.RightButton
                onClicked: e => e.button === Qt.RightButton ? r.clicDroit() : r.choisi() }
    RowLayout {
        anchors.fill: parent; anchors.leftMargin: r.numero ? 18 : 22; anchors.rightMargin: 18; spacing: 14
        Item {
            visible: r.numero > 0; Layout.preferredWidth: 42; Layout.fillHeight: true
            Titre { anchors.centerIn: parent; visible: !r.active && !r.survol; text: String(r.numero).padStart(2, "0"); font.pixelSize: 17; color: hibiki.couleurs.outline }
            Icone { anchors.centerIn: parent; visible: r.survol && !(r.active && hibiki.joue); text: "play_arrow"; taille: 26; color: hibiki.couleurs.primary }
            Icone { anchors.centerIn: parent; visible: r.survol && r.active && hibiki.joue; text: "pause"; taille: 26; color: hibiki.couleurs.primary }
            Egaliseur { anchors.centerIn: parent; visible: r.active && !r.survol }
        }
        Pochette { source: r.image; rayon: 3; Layout.preferredWidth: 48; Layout.preferredHeight: 48 }
        ColumnLayout {
            spacing: 2; Layout.fillWidth: true
            Text { text: r.titre; textFormat: Text.PlainText; font.pixelSize: 15; font.weight: r.active ? Font.Bold : Font.Medium; elide: Text.ElideRight; Layout.fillWidth: true
                   color: r.active ? hibiki.couleurs.primary : hibiki.couleurs.onSurface }
            Text { text: r.sous; textFormat: Text.PlainText; font.pixelSize: 13; elide: Text.ElideRight; Layout.fillWidth: true; color: hibiki.couleurs.onSurfaceVariant }
        }
        RowLayout { id: fin; spacing: 2 }
        Text { visible: r.duree > 0; text: Math.floor(r.duree / 60) + ":" + String(r.duree % 60).padStart(2, "0"); Layout.preferredWidth: 36; horizontalAlignment: Text.AlignRight
               font.pixelSize: 13; font.features: { "tnum": 1 }; color: hibiki.couleurs.onSurfaceVariant }
    }
}
