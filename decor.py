"""Le décor d'une playlist, tiré de ses pochettes : les plus colorées, leur teinte et un mot en japonais."""
import collections, colorsys, re
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QImage, QImageReader

_vus = {}   # pochette -> (vivacité, teinte)
JAPONAIS = re.compile(r"^[\u3040-\u30ff\u3400-\u9fff・ー]{2,6}$")


def _regarder(f):
    """Vivacité de l'image et sa teinte dominante, de 0 à 1."""
    cle = str(f)
    if cle not in _vus:
        poids, total = collections.Counter(), 0
        lecteur = QImageReader(str(f))
        lecteur.setScaledSize(QSize(24, 24))
        i = lecteur.read().convertToFormat(QImage.Format.Format_RGB888)
        if i.isNull():
            return 0, None
        pixels = i.constBits().asstring(i.sizeInBytes())
        for r, v, b in zip(pixels[::3], pixels[1::3], pixels[2::3]):
            t, _, s = colorsys.rgb_to_hls(r / 255, v / 255, b / 255)
            force = (max(r, v, b) - min(r, v, b)) / 255
            if force > .12:
                poids[int(t * 24) % 24] += force
                total += force
        teinte = None
        if total > 12:
            n = max(poids, key=lambda k: poids[k] + .5 * (poids[(k + 1) % 24] + poids[(k - 1) % 24]))
            teinte = (n + .5) / 24
        _vus[cle] = total, teinte
    return _vus[cle]


def decor(racine, morceaux, prises=()):
    """images : 3 pochettes ; teinte et encre : couleurs lisibles ensemble ; signe : l'artiste s'il s'écrit en japonais.
    prises : teintes des autres playlists, évitées quand les pochettes laissent le choix."""
    albums = {}
    for m in morceaux:
        if m["pochette"]:
            albums.setdefault(m["album"] or m["titre"], m["pochette"])
    notes = [(*_regarder(racine / p), p) for p in list(albums.values())[:16]]
    notes.sort(key=lambda x: -x[0])
    teintes = [t for _, t, _ in notes if t is not None]
    loin = lambda t: all(min(abs(t - a), 1 - abs(t - a)) > .06 for a in prises)
    teinte = next((t for t in teintes if loin(t)), teintes[0] if teintes else None)
    # La pochette qui a donné la teinte passe devant.
    images = sorted(notes, key=lambda x: x[1] != teinte or teinte is None)
    signe = ""
    if morceaux:
        nom, n = collections.Counter(m["artiste"].split(",")[0].strip() for m in morceaux).most_common(1)[0]
        if n * 2 > len(morceaux) and JAPONAIS.match(nom):
            signe = nom
    hexa = lambda l, s: "#%02x%02x%02x" % tuple(round(255 * x) for x in colorsys.hls_to_rgb(teinte, l, s))
    return {"images": [p for *_, p in images[:3]], "signe": signe, "ton": teinte,
            "teinte": hexa(.76, .62) if teinte is not None else "", "encre": hexa(.13, .5) if teinte is not None else ""}
