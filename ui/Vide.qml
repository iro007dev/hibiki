import QtQuick
Column {
    property string icone
    property string titre
    property string texte
    spacing: 8; width: Math.min(420, parent.width - 40)
    Icone { text: parent.icone; taille: 46; color: hibiki.couleurs.primary; width: parent.width }
    Titre { text: parent.titre; font.pixelSize: 22
           width: parent.width; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
    Text { text: parent.texte; font.pixelSize: 14; color: hibiki.couleurs.onSurfaceVariant; lineHeight: 1.25
           width: parent.width; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
}
