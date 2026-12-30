import QtQuick
// Écriture verticale japonaise ; les autres écritures sont tournées d'un quart de tour.
Item {
    id: v
    property string texte
    property int taille: 24
    property color encre: hibiki.couleurs.onPrimary
    property real hauteurMax: 1000
    readonly property bool japonais: /^[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef・\s]+$/.test(texte)
    readonly property int places: Math.max(1, Math.floor(hauteurMax / (taille * 1.08)))
    readonly property var signes: !japonais ? [] : texte.length <= places ? Array.from(texte) : Array.from(texte).slice(0, places - 1).concat("…")
    implicitWidth: japonais ? taille * 1.2 : couche.implicitHeight
    implicitHeight: japonais ? colonne.height : Math.min(hauteurMax, couche.implicitWidth)
    Column {
        id: colonne
        visible: v.japonais; anchors.horizontalCenter: parent.horizontalCenter
        Repeater {
            model: v.signes
            Titre {
                required property string modelData
                width: v.taille * 1.2; height: v.taille * 1.08; elide: Text.ElideNone
                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                text: modelData; font.pixelSize: v.taille; color: v.encre
                rotation: "ー〜～…（）「」".includes(modelData) ? 90 : 0
            }
        }
    }
    Titre {
        id: couche
        visible: !v.japonais; anchors.centerIn: parent; rotation: 90
        width: Math.min(implicitWidth, v.hauteurMax); text: v.japonais ? "" : v.texte; font.pixelSize: v.taille; color: v.encre
    }
}
