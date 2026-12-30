"""Palette de l'interface tirée d'une image de fond."""
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QImageReader

try:
    from materialyoucolor.dynamiccolor.material_dynamic_colors import MaterialDynamicColors
    from materialyoucolor.hct import Hct
    from materialyoucolor.quantize import QuantizeCelebi
    from materialyoucolor.scheme.scheme_tonal_spot import SchemeTonalSpot
    from materialyoucolor.score.score import Score
except ImportError:
    MaterialDynamicColors = None

NOMS = ("surface surfaceContainerLow surfaceContainer surfaceContainerHigh surfaceContainerHighest onSurface "
        "onSurfaceVariant outline outlineVariant inverseSurface primary onPrimary primaryContainer "
        "onPrimaryContainer tertiary").split()

# Sans image et sans thème caelestia
SECOURS = dict(zip(NOMS, "#141218 #1d1b20 #211f26 #2b2930 #36343b #e6e0e9 #cac4d0 #938f99 #49454f #e6e0e9 "
                         "#d0bcff #381e72 #4f378b #eaddff #efb8c8".split()))


def pixels(chemin, largeur=96):
    lecteur = QImageReader(str(chemin))
    t = lecteur.size()
    if t.isValid():
        lecteur.setScaledSize(t.scaled(QSize(largeur, largeur), Qt.AspectRatioMode.KeepAspectRatio))
    i = lecteur.read()
    if i.isNull():
        return []
    i = i.convertToFormat(QImage.Format.Format_RGB888)
    o, pas = i.constBits().asstring(i.sizeInBytes()), i.bytesPerLine()
    return [tuple(o[y * pas + x * 3:y * pas + x * 3 + 3]) for y in range(i.height()) for x in range(i.width())]


def rvb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def melange(a, b, part):
    """Couleur a avec une part de b."""
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * part) for x, y in zip(rvb(a), rvb(b)))


def luminance(c):
    return sum(k * (v / 3294.6 if v <= 10.31 else ((v / 255 + .055) / 1.055) ** 2.4)
               for k, v in zip((.2126, .7152, .0722), c))


def contraste(a, b):
    a, b = sorted((luminance(a), luminance(b)))
    return (b + .05) / (a + .05)


def lisibilite(texte, surface, px, voile):
    """Contraste du texte sur l'image voilée, en ignorant les 2 % de points les pires."""
    t, s = rvb(texte), rvb(surface)
    v = sorted(contraste(t, [voile * a + (1 - voile) * b for a, b in zip(s, p)]) for p in px)
    return v[len(v) // 50]


def palette(chemin):
    """Couleurs accordées à l'image, ou None si on ne peut pas les calculer."""
    px = pixels(chemin) if MaterialDynamicColors else []
    if not px:
        return None
    clarte = sum(.2126 * r + .7152 * v + .0722 * b for r, v, b in px) / len(px) / 255
    dominante = Score.score(QuantizeCelebi([[*p, 255] for p in px], 128))[0]
    sombre = clarte < .55
    naturel, autre = _schema(dominante, sombre, px), _schema(dominante, not sombre, px)
    # L'autre mode seulement s'il laisse voir l'image nettement mieux.
    return autre if autre["voile"] <= naturel["voile"] - .08 else naturel


def _schema(dominante, sombre, px):
    schema = SchemeTonalSpot(Hct.from_int(dominante), sombre, 0.0)
    roles = MaterialDynamicColors()
    c = {n: "#%02x%02x%02x" % tuple(getattr(roles, n).get_hct(schema).to_rgba()[:3]) for n in NOMS}
    # Sur une image, les teintes discrètes se perdent : on les rapproche du texte principal.
    c["onSurfaceVariant"] = melange(c["onSurfaceVariant"], c["onSurface"], .45)
    c["outline"] = melange(c["outline"], c["onSurface"], .4)
    # Le voile le plus léger qui laisse tout lisible.
    echantillon = px[::11]
    c["voile"] = next((v / 100 for v in range(56, 92, 2)
                       if lisibilite(c["onSurfaceVariant"], c["surface"], echantillon, v / 100) >= 4.6
                       and lisibilite(c["primary"], c["surface"], echantillon, v / 100) >= 4.6
                       and lisibilite(c["outline"], c["surface"], echantillon, v / 100) >= 3), .92)
    return c
