import QtQuick
import QtQuick.Effects
// Le vinyle et sa pochette, avec l'obi : la bande de papier des disques japonais
Item {
    id: d
    property string source
    property string artiste
    property bool tourne: false
    property bool sorti: true
    readonly property real cote: height
    implicitWidth: cote * (sorti ? 1.36 : 1)
    Item {
        id: vinyle
        width: d.cote * 0.95; height: width; anchors.verticalCenter: parent.verticalCenter
        x: d.sorti ? d.cote * 0.41 : d.cote * 0.02
        Behavior on x { NumberAnimation { duration: 450; easing.type: Easing.OutCubic } }
        Item {
            id: plateau
            anchors.fill: parent
            // Une image toutes les 80 ms, comme un dessin animé : quatre fois moins de calcul qu'une rotation continue.
            Timer { interval: 80; repeat: true; running: d.tourne && Qt.application.state === Qt.ApplicationActive; onTriggered: plateau.rotation = (plateau.rotation + 4) % 360 }
            Rectangle { anchors.fill: parent; radius: width / 2; color: "#100f12"; border.width: 1; border.color: "#3a383e" }
            Repeater {
                model: 9
                Rectangle { required property int index; anchors.centerIn: parent; width: vinyle.width * (0.94 - index * 0.062); height: width; radius: width / 2
                            color: "transparent"; border.width: 1; border.color: index % 3 ? "#1d1c20" : "#2c2a30" }
            }
            Pochette { anchors.centerIn: parent; width: vinyle.width * 0.36; height: width; rayon: width / 2; source: d.source }
            Rectangle { anchors.centerIn: parent; width: vinyle.width * 0.36 + 4; height: width; radius: width / 2; color: "transparent"; border.width: 4; border.color: "#100f12"; antialiasing: true }
            Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 5; color: hibiki.couleurs.surface }
        }
    }
    Pochette { width: d.cote; height: d.cote; source: d.source; rayon: 3 }
    Rectangle {
        id: obi
        width: Math.max(40, d.cote * 0.17); height: d.cote; color: hibiki.couleurs.primary
        Trame { anchors.bottom: parent.bottom; width: parent.width; height: parent.height * 0.3; encre: hibiki.couleurs.onPrimary; opacity: 0.25; pas: 7 }
        Vertical { anchors.horizontalCenter: parent.horizontalCenter; y: 16; texte: d.artiste; taille: obi.width * 0.5; hauteurMax: d.cote - obi.width - 40 }
        Titre { text: "響"; anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 10; font.pixelSize: obi.width * 0.56; color: hibiki.couleurs.onPrimary }
    }
}
