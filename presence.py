"""« Écoute Hibiki » sur le profil Discord, par la prise locale de Discord ou Vesktop."""
import json, os, re, socket, struct, threading, time, urllib.parse, uuid
from pathlib import Path

import sources

APPLI = "1587489053190656044"  # « Application ID » de discord.com/developers/applications (public, ce n'est pas un secret)

LOGO = "https://cdn.discordapp.com/app-icons/1587489053190656044/e7b4897adb90c78da68a5347e48c7b83.png?size=256"


def _dossiers():
    d = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
    return [d, d / "app/com.discordapp.Discord", d / "app/dev.vencord.Vesktop"]


def _texte(s):
    """Discord refuse moins de 2 ou plus de 128 caractères : « 茜 » reçoit un caractère invisible."""
    s = (s or "").strip()[:128]
    return s + "\u200b" if len(s) == 1 else s


def activite(m, ms, image, maintenant=None):
    debut = int((maintenant or time.time()) * 1000 - ms)
    a = {"type": 2, "details": _texte(m["titre"]), "state": _texte(m["artiste"]), "instance": False,
         "timestamps": {"start": debut, "end": debut + m["duree"] * 1000}}
    # La pochette en grand et le logo dans le coin ; sans pochette, le logo en grand.
    a["assets"] = {"large_image": image or LOGO, "large_text": _texte(m["album"] or m["titre"])}
    if image:
        a["assets"].update(small_image=LOGO, small_text="Hibiki")
    return a


class Presence:
    def __init__(self, appli=None):
        self.appli = APPLI if appli is None else appli
        self._voulu, self._neuf, self._prise, self._fini = None, threading.Event(), None, False
        self._images = {}
        if self.appli:
            threading.Thread(target=self._tourner, daemon=True).start()

    def montrer(self, m, ms=0):
        """m : le morceau en cours, ou None pour ne rien afficher."""
        self._voulu = (m, ms, time.time()) if m else None
        self._neuf.set()

    def fermer(self):
        self._fini = True
        self._neuf.set()
        self._couper()

    # ----- dans le fil -----
    def _tourner(self):
        while not self._fini:
            self._neuf.wait()
            self._neuf.clear()
            voulu = self._voulu
            if self._fini or (not voulu and not self._prise):
                continue
            try:
                if not self._prise:
                    self._brancher()
                self._activer(voulu)
                time.sleep(4)  # Discord n'accepte que 5 changements en 20 s
            except (OSError, ValueError, struct.error):
                self._couper()
                if voulu and not self._fini:  # Discord fermé ou pas encore lancé
                    self._neuf.wait(20)
                    self._neuf.set()

    def _brancher(self):
        for d in _dossiers():
            for n in range(10):
                p = d / f"discord-ipc-{n}"
                if not p.exists():
                    continue
                s = socket.socket(socket.AF_UNIX)
                s.settimeout(5)
                try:
                    s.connect(str(p))
                    self._prise = s
                    self._envoyer(0, {"v": 1, "client_id": self.appli})
                    if self._lire().get("evt") == "READY":
                        return
                except (OSError, ValueError, struct.error):
                    pass
                self._couper()
        raise OSError("Discord absent")

    def _activer(self, voulu):
        a = None
        if voulu:
            m, ms, quand = voulu
            image = self._image(m)
            if self._voulu is not voulu:
                return  # le morceau a changé pendant la recherche de la pochette
            a = activite(m, ms, image, quand)
        self._envoyer(1, {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid(), "activity": a}, "nonce": str(uuid.uuid4())})
        r = self._lire()
        if r.get("evt") == "ERROR":
            print("discord :", str(r.get("data"))[:200], flush=True)

    def _image(self, m):
        """Une adresse publique de la pochette : Discord ne peut pas lire celles du disque."""
        cle = m["cle"]
        if cle not in self._images:
            image = ""
            if cle.startswith("youtube:"):
                image = f"https://i.ytimg.com/vi/{cle[8:]}/hqdefault.jpg"
            elif re.fullmatch(r"apple:\d+", cle):
                try:
                    r = json.loads(sources.http("https://itunes.apple.com/lookup?" + urllib.parse.urlencode({"id": cle[6:], "country": "jp"})))["results"]
                    image = r[0]["artworkUrl100"].replace("100x100bb", "512x512bb") if r else ""
                except (OSError, ValueError, KeyError):
                    return ""  # sans réseau : on réessaiera
            self._images[cle] = image
        return self._images[cle]

    def _envoyer(self, op, d):
        b = json.dumps(d).encode()
        self._prise.sendall(struct.pack("<II", op, len(b)) + b)

    def _recevoir(self, n):
        b = b""
        while len(b) < n:
            x = self._prise.recv(n - len(b))
            if not x:
                raise OSError("Discord a coupé")
            b += x
        return b

    def _lire(self):
        while True:
            op, n = struct.unpack("<II", self._recevoir(8))
            d = json.loads(self._recevoir(n) or b"{}")
            if op == 3:  # ping
                self._envoyer(4, d)
            elif op == 2:
                raise OSError(str(d))
            else:
                return d

    def _couper(self):
        p, self._prise = self._prise, None
        if p:
            p.close()
