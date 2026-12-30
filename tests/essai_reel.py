"""Essai réel dans un dossier jetable, sur un bus D-Bus privé : python3 essai_reel.py DOSSIER"""
import functools, os, subprocess, sys, time
print = functools.partial(print, flush=True)
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
R = Path(sys.argv[1]); R.mkdir(parents=True, exist_ok=True)
os.environ["HIBIKI_DOSSIER"] = str(R)
import hibiki
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQuick import QQuickWindow
hibiki.REGLAGES = R / "reglages.json"
app = QGuiApplication(sys.argv)
moteur, h = hibiki.creer(app, R)
assert moteur.rootObjects(), "interface non chargée"
w = moteur.rootObjects()[0]
h.volume = 0
def attendre(cond, s, quoi):
    fin = time.time() + s
    while not cond():
        app.processEvents(); time.sleep(.01)
        if time.time() > fin: print("ECHEC", quoi, h._erreur, [(d["etat"], d["erreur"]) for d in h._telech.l]); os._exit(1)
    print("ok", quoi, flush=True)
def pause(s):
    fin = time.time() + s
    while time.time() < fin: app.processEvents(); time.sleep(.01)
def photo(n): pause(.8); w.grabWindow().save(str(R / f"{n}.png"))
photo("0-vide")
h.chercher("ikimono gakari blue bird", "youtube")
w.setProperty("page", "chercher")
attendre(lambda: not h._cherche, 45, "recherche YouTube")
pause(1.5); photo("1-recherche")
h.telecharger(h._resultats.l[0]["cle"])
h._demarrer({"cle": "spotify:essai", "titre": "Bloqué", "artiste": "Fally Ipupa", "album": "", "brut": "Bloqué",
             "chaine": "", "duree": 0, "vignette": "", "url": "", "site": "spotify"})
w.setProperty("page", "telech"); photo("2-telech")
attendre(lambda: not h.jobs, 100, "téléchargements")
print([(d["titre"], d["etat"], d["erreur"]) for d in h._telech.l])
w.setProperty("page", "biblio"); photo("3-biblio")
h.toutJouer(False)
attendre(lambda: h.joue and h.lecteur.position() > 500, 10, "lecture")
h.aller(60000); pause(1)
r = subprocess.Popen(["gdbus", "call", "--session", "-d", hibiki.NOM, "-o", "/org/mpris/MediaPlayer2", "-m",
                      "org.freedesktop.DBus.Properties.GetAll", "org.mpris.MediaPlayer2.Player"], stdout=subprocess.PIPE, text=True)
attendre(lambda: r.poll() is not None, 5, "MPRIS répond"); print(r.stdout.read()[:600])
w.setProperty("grand", True); photo("4-paroles")
print("paroles", len(h._paroles), "ligne", h._ligne)
w.setProperty("grand", False); w.setWidth(640); photo("5-etroit")
avant = h.morceau["id"]; h.suivant(); pause(.5); print("suivant", avant, "->", h.morceau["id"])
h.lecteur.setPosition(h.lecteur.duration() - 700); pause(2.5); print("fin de liste, joue =", h.joue)
h.fermer(); os._exit(0)
