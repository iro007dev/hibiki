"""Spotify réel, playlist, annulation, reprise, suppression : python3 essai_gestion.py DOSSIER"""
import functools, os, sys, time
from pathlib import Path
print = functools.partial(print, flush=True)
sys.path.insert(0, str(Path(__file__).parent.parent))
R = Path(sys.argv[1]); R.mkdir(parents=True, exist_ok=True)
import hibiki, sources
from PyQt6.QtGui import QGuiApplication
hibiki.REGLAGES = R / "reglages.json"
app = QGuiApplication(sys.argv)
h = hibiki.Hibiki(R); h.volume = 0
h.message.connect(lambda t: print("message:", t))
def attendre(cond, s, quoi):
    fin = time.time() + s
    while not cond():
        app.processEvents(); time.sleep(.01)
        if time.time() > fin: print("ECHEC", quoi, h._erreur, [(d["etat"], d["erreur"]) for d in h._telech.l]); os._exit(1)
    print("ok", quoi)
h.chercher("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M", "youtube")
attendre(lambda: not h._cherche, 30, "liste Spotify"); print(h._titre_res, h._resultats.count)
assert h._resultats.count > 10
h._resultats.remplacer(h._resultats.l[:3])
h.toutTelecharger(); assert len(h.jobs) == 3
trois = [p["cle"] for p in h._resultats.l]
h.annuler(trois[2])
attendre(lambda: any(d["etat"] == "telecharge" for d in h._telech.l), 45, "premier en route")
time.sleep(0); h.annuler(next(d["cle"] for d in h._telech.l if d["etat"] == "telecharge"))
attendre(lambda: not h.jobs, 70, "reste terminé")
print([(d["titre"], d["etat"], d["erreur"]) for d in h._telech.l], "attente", len(h.bib.attente()))
assert h._biblio.count == 1 and not h.bib.attente()
pl = h.playlists[0]; print(pl); assert pl["nb"] == 1
m3u = next((R / "Playlists").glob("*.m3u8")); print(m3u.read_text())
assert (m3u.parent / m3u.read_text().splitlines()[2]).exists()
# reprise : un titre laissé en attente repart avec une nouvelle instance
h.bib.mettre_attente({"cle": "youtube:absent00000", "titre": "x", "artiste": "y", "album": "", "brut": "", "chaine": "",
                      "duree": 0, "vignette": "", "url": "https://www.youtube.com/watch?v=absent00000", "site": "youtube"})
h2 = hibiki.Hibiki(R); assert len(h2.jobs) == 1; print("ok reprise")
h = h2
attendre(lambda: not h.jobs, 40, "erreur rendue"); print(h._telech.l[0]["etat"], "|", h._telech.l[0]["erreur"])
h.annuler("youtube:absent00000"); assert not h.bib.attente() and h._telech.count == 0
m = h._biblio.l[0]; f = R / m["fichier"]
h.aimer(m["id"]); h.voir("favoris"); assert h._biblio.count == 1
h.filtrer("zzz"); assert h._biblio.count == 0; h.filtrer("")
h.supprimer(m["id"]); assert not f.exists() and h._biblio.count == 0 and h.playlists[0]["nb"] == 0
print("TOUT EST BON"); os._exit(0)
