import QtQuick
import QtQuick.Controls.Basic
Slider {
    id: s
    implicitHeight: 22; hoverEnabled: true
    background: Rectangle {
        x: s.leftPadding; y: s.height / 2 - 2; width: s.availableWidth; height: 4; radius: 2
        color: hibiki.couleurs.outlineVariant
        Rectangle { width: s.visualPosition * parent.width; height: 4; radius: 2; color: hibiki.couleurs.primary }
    }
    handle: Rectangle {
        x: s.leftPadding + s.visualPosition * (s.availableWidth - width); y: s.height / 2 - height / 2
        width: 14; height: 14; radius: 7; color: hibiki.couleurs.primary
        scale: s.hovered || s.pressed || s.visualFocus ? 1 : 0
        Behavior on scale { NumberAnimation { duration: 120 } }
    }
}
