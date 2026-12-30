"""Écouter capot fermé, et éteindre l'écran sans couper la musique."""
import subprocess
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

CHAUD, LONGTEMPS = 85, 15   # degrés, et nombre de mesures de suite (toutes les 2 s)
BATTERIE = 15               # pour cent


def _ecran(action, interne=False):
    """action : enable ou disable. interne : seulement l'écran du portable."""
    cible = ""
    if interne:
        nom = next((p.name.split("-", 1)[1] for p in Path("/sys/class/drm").glob("card*-eDP-*")), None)
        if not nom:
            return False
        cible = f', monitor = "{nom}"'
    try:
        r = subprocess.run(["hyprctl", "dispatch", f'hl.dsp.dpms({{ action = "{action}"{cible} }})'],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.stdout.strip() == "ok"


def capot_ferme():
    return any("closed" in p.read_text() for p in Path("/proc/acpi/button/lid").glob("*/state"))


def temperature():
    """Celle du processeur, 0 si elle est inconnue."""
    for p in Path("/sys/class/hwmon").glob("hwmon*"):
        try:
            if (p / "name").read_text().strip() in ("coretemp", "k10temp"):
                return int((p / "temp1_input").read_text()) / 1000
        except (OSError, ValueError):
            pass
    return 0


def batterie():
    """Pourcentage restant quand le PC est sur batterie, sinon 100."""
    for p in Path("/sys/class/power_supply").glob("BAT*"):
        try:
            if (p / "status").read_text().strip() == "Discharging":
                return int((p / "capacity").read_text())
        except (OSError, ValueError):
            pass
    return 100


class Veille(QObject):
    alerte = pyqtSignal(str)  # capot fermé : il vaut mieux arrêter la musique

    def __init__(self, permis, parent=None):
        super().__init__(parent)
        self.permis, self._joue, self._verrou, self._noir = permis, False, None, False
        self._chaud = 0
        # Un court silence entre deux morceaux ne doit pas endormir le PC.
        self._fin = QTimer(self, singleShot=True, interval=5000, timeout=self._lacher)
        self._guet = QTimer(self, interval=2000, timeout=self._regarder)

    def joue(self, oui):
        self._joue = oui
        self._accorder()

    def permettre(self, oui):
        self.permis = oui
        self._accorder()

    def _accorder(self):
        if self._joue and self.permis:
            self._fin.stop()
            self._tenir()
        elif not self.permis:
            self._fin.stop()
            self._lacher()
        elif self._verrou and not self._fin.isActive():
            self._fin.start()

    def _tenir(self):
        if self._verrou and self._verrou.poll() is None:
            return
        try:
            # « cat » attend sur notre tuyau : si Hibiki s'arrête, même brutalement, le blocage tombe avec lui.
            self._verrou = subprocess.Popen(
                ["systemd-inhibit", "--what=handle-lid-switch", "--mode=block", "--who=Hibiki", "--why=Musique en cours", "cat"],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self._verrou = None
            return
        self._guet.start()

    def _lacher(self):
        v, self._verrou = self._verrou, None
        if v:
            v.stdin.close()
            try:
                v.wait(2)
            except subprocess.TimeoutExpired:
                v.kill()
        if not self._noir:
            self._guet.stop()

    def _regarder(self):
        """Capot fermé : l'écran du portable s'éteint aussi. Il se rallume à l'ouverture."""
        ferme = capot_ferme()
        if ferme and self._joue and self._verrou:
            self._chaud = self._chaud + 1 if temperature() >= CHAUD else 0
            if self._chaud >= LONGTEMPS:
                self.alerte.emit("Le PC chauffait trop capot fermé.")
            elif batterie() < BATTERIE:
                self.alerte.emit("La batterie était presque vide.")
        else:
            self._chaud = 0
        if ferme and not self._noir and self._verrou:
            self._noir = _ecran("disable", True)
        elif not ferme and self._noir:
            _ecran("enable", True)
            self._noir = False
            if not self._verrou:
                self._guet.stop()

    def eteindre(self):
        return _ecran("disable")

    def fermer(self):
        self._fin.stop()
        self._lacher()
        if self._noir:
            _ecran("enable", True)
        self._guet.stop()
