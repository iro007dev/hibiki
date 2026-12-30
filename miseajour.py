"""Applique les modifications du code sans que l'on ait à fermer l'appli.

Interface (ui/) : la fenêtre est rechargée, la musique continue.
Python : l'appli se remplace elle-même et reprend où elle en était."""
import json, os, subprocess, sys
from pathlib import Path
from PyQt6.QtCore import QObject, QProcess, QTimer, QUrl

ICI = Path(__file__).resolve().parent
SESSION = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "hibiki-session.json"


def empreinte():
    r = {}
    for f in [*ICI.glob("*.py"), *(ICI / "ui").iterdir()]:
        try:
            r[f] = f.stat().st_mtime_ns
        except OSError:
            pass
    return r


class MiseAJour(QObject):
    def __init__(self, moteur, h, verrou, periode=1500):
        super().__init__()
        self.moteur, self.h, self.verrou = moteur, h, verrou
        self.faite = self.vue = empreinte()
        self.essai = None
        self.horloge = QTimer(self)
        self.horloge.timeout.connect(self.regarder)
        self.horloge.start(periode)

    def regarder(self):
        e = empreinte()
        # On attend que rien n'ait bougé pendant une période : l'écriture est finie.
        if e != self.vue:
            self.vue = e
            return
        if e == self.faite or self.essai:
            return
        change = {f for f in e.keys() | self.faite.keys() if e.get(f) != self.faite.get(f)}
        self.faite = e
        if any(f.suffix == ".py" for f in change):
            self.verifier()
        else:
            self.recharger()

    def verifier(self):
        """Essaie le nouveau code à part avant de lui laisser la place."""
        p = self.essai = QProcess(self)
        p.setWorkingDirectory(str(ICI))
        p.finished.connect(self.verdict)
        p.start(sys.executable, [str(ICI / "miseajour.py")])

    def verdict(self, code, _etat):
        err = bytes(self.essai.readAllStandardError()).decode(errors="replace").strip()
        self.essai = None
        if code:
            print(err, file=sys.stderr, flush=True)
            self.h.message.emit("Modification ignorée, le code a une erreur : " + (err.splitlines() or ["?"])[-1][:140])
            return
        self.relancer()

    def recharger(self):
        ancienne = self.moteur.rootObjects()[-1]
        self.moteur.clearComponentCache()
        nb = len(self.moteur.rootObjects())
        self.moteur.load(QUrl.fromLocalFile(str(ICI / "ui/Main.qml")))
        if len(self.moteur.rootObjects()) == nb:
            self.h.message.emit("Modification ignorée, l'interface a une erreur.")
            return
        self.moteur.rootObjects()[-1].setProperty("page", ancienne.property("page"))
        self.moteur.rootObjects()[-1].setProperty("grand", ancienne.property("grand"))
        ancienne.setVisible(False)
        ancienne.deleteLater()
        self.h.message.emit("Hibiki est à jour.")

    def relancer(self):
        f = self.moteur.rootObjects()[-1]
        SESSION.write_text(json.dumps({**self.h.session(), "page": f.property("page"), "grand": f.property("grand")}))
        self.h.fermer()
        if self.verrou:
            self.verrou.unlock()
        os.execv(sys.executable, [sys.executable, str(ICI / "hibiki.py")])


def reprendre(moteur, h):
    """Remet l'appli dans l'état laissé par relancer()."""
    try:
        s = json.loads(SESSION.read_text())
        SESSION.unlink()
    except (OSError, ValueError):
        return
    try:
        h.restaurer(s)
        for n in ("page", "grand"):
            moteur.rootObjects()[-1].setProperty(n, s[n])
    except (KeyError, TypeError, IndexError) as e:
        print("session non reprise :", repr(e), file=sys.stderr)
    QTimer.singleShot(600, lambda: h.message.emit("Hibiki est à jour."))


if __name__ == "__main__":
    # Lancé par verifier() : compile et importe tout, sans ouvrir l'appli.
    for fichier in ICI.glob("*.py"):
        compile(fichier.read_text(), fichier.name, "exec")
    import hibiki  # noqa: F401
