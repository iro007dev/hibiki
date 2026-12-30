"""Import de fichiers du disque : python3 essai_import.py DOSSIER SOURCES (voir les noms attendus dans le code)"""
import os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
R, SRC = Path(sys.argv[1]), Path(sys.argv[2])
import hibiki
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QGuiApplication
hibiki.REGLAGES = R / "reglages.json"
app = QGuiApplication(sys.argv)
h = hibiki.Hibiki(R)
msgs = []; h.message.connect(msgs.append)
P = {"cle": "apple:1", "titre": "冬眠", "artiste": "ヨルシカ", "album": "負け犬にアンコールはいらない", "brut": "冬眠", "chaine": "",
     "duree": 301, "vignette": "", "url": "https://www.youtube.com/watch?v=absent00000", "site": "spotify"}
h.bib.mettre_attente(P); h.bib.creer_playlist("Yorushika", ["apple:1"])
u = lambda f: QUrl.fromLocalFile(str(f))
def attendre():
    fin = time.time() + 40
    while h.jobs and time.time() < fin: app.processEvents(); time.sleep(.01)
    assert not h.jobs
h.importer([u(SRC)]); print(msgs); attendre()
m = h.bib.morceaux(); print(m, h.playlists)
assert len(m) == 1 and m[0]["cle"] == "apple:1" and m[0]["artiste"] == "ヨルシカ" and m[0]["pochette"]
assert not h.bib.attente() and h.playlists[0]["nb"] == 1 and (R / m[0]["fichier"]).is_file() and (SRC / "01.flac").is_file()
h.importer([u(SRC / "casse.mp3")]); h.importer([u(SRC / "prot.m4p")]); print(msgs)
assert len(h.bib.morceaux()) == 1
print("OK"); sys.stdout.flush(); os._exit(0)
