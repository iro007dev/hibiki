import QtQuick
import QtQuick.Window
Window {
    visible: true; width: 520; height: 220; title: "Hibiki"; color: "#16131a"
    Text {
        anchors.centerIn: parent; width: parent.width - 60; wrapMode: Text.Wrap; color: "#efe6ea"; font.pixelSize: 16; lineHeight: 1.3
        text: "Le disque où se trouve ta musique n'est pas monté.\n\nOuvre-le dans ton gestionnaire de fichiers, puis relance Hibiki."
    }
}
