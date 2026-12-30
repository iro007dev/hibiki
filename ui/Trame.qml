import QtQuick
// Trame d'impression : des points qui grossissent de la gauche vers la droite (ou l'inverse)
Canvas {
    id: t
    property color encre: hibiki.couleurs.primary
    property real pas: 9
    property bool inverse: false
    onEncreChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        const g = getContext("2d"); g.reset(); g.fillStyle = encre
        const p = pas * 0.7071
        for (let j = 0; j * p < height + p; j++)
            for (let i = 0; i * pas < width + pas; i++) {
                const x = i * pas + (j % 2 ? pas / 2 : 0), y = j * p
                const part = Math.min(1, Math.max(0, inverse ? 1 - x / width : x / width))
                const rayon = part * part * pas * 0.42
                if (rayon < 0.35) continue
                g.beginPath(); g.arc(x, y, rayon, 0, 2 * Math.PI); g.fill()
            }
    }
}
