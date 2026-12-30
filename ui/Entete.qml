import QtQuick
import QtQuick.Effects
import QtQuick.Layouts
// Haut de page : titre, détail, boutons, et la planche à droite
Item {
    id: e
    property string titre
    property string detail
    property string signe
    property var images: []
    property bool grand: false
    property var decor: null    // couleurs et image propres à une playlist
    readonly property bool orne: !!decor && decor.teinte !== ""
    default property alias boutons: rang.data
    implicitHeight: grand ? 184 : 104
    clip: true
    Rectangle { anchors.fill: parent; color: hibiki.couleurs.surfaceContainer; opacity: hibiki.fond !== "" ? 0.55 : 1 }
    Item { // la pochette de la playlist, floue, derrière le titre
        anchors { left: parent.left; top: parent.top; bottom: parent.bottom; right: planche.left; rightMargin: -40 }
        visible: e.orne; clip: true
        Image {
            anchors.fill: parent; source: e.orne ? e.decor.images[0] : ""; asynchronous: true; fillMode: Image.PreserveAspectCrop; sourceSize.height: 160
            opacity: status === Image.Ready ? 0.5 : 0
            Behavior on opacity { NumberAnimation { duration: 250 } }
            layer.enabled: true; layer.effect: MultiEffect { blurEnabled: true; blur: 1; blurMax: 48; autoPaddingEnabled: false }
        }
        Rectangle { anchors.fill: parent; gradient: Gradient { orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.alpha(hibiki.couleurs.surfaceContainer, 0.88) }
            GradientStop { position: 1; color: Qt.alpha(hibiki.couleurs.surfaceContainer, 0.45) } } }
    }
    Trame { encre: e.orne ? e.decor.teinte : hibiki.couleurs.primary; anchors.right: planche.left; anchors.rightMargin: -40; width: Math.min(300, parent.width * 0.4); height: parent.height; opacity: 0.22 }
    Planche {
        id: planche
        anchors.right: parent.right; height: parent.height; signe: e.signe; fondSigne: e.orne ? e.decor.teinte : hibiki.couleurs.primary; encre: e.orne ? e.decor.encre : hibiki.couleurs.onPrimary; images: e.grand ? e.images : []
        // Les images laissent toujours la place aux boutons.
        width: Math.min(e.grand && e.images.length > 1 ? Math.min(parent.width * 0.46, 660) : bandeau + 40, parent.width - rang.implicitWidth - 40)
    }
    ColumnLayout {
        anchors { left: parent.left; right: planche.left; top: parent.top; bottom: parent.bottom; leftMargin: 24; rightMargin: 4 }
        spacing: 2
        Item { Layout.fillHeight: true }
        Titre {
            text: e.titre; Layout.fillWidth: true; font.pixelSize: e.grand ? 44 : 32
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 22; Accessible.role: Accessible.Heading
        }
        Text { visible: text !== ""; text: e.detail; textFormat: Text.PlainText; font.pixelSize: 14; color: hibiki.couleurs.onSurfaceVariant; elide: Text.ElideRight; Layout.fillWidth: true }
        RowLayout { id: rang; visible: children.length > 0; spacing: 10; Layout.topMargin: 12; Layout.leftMargin: 4 }
        Item { Layout.fillHeight: true }
    }
}
