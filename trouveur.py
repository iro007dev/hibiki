"""Trouve les vraies chansons déjà présentes sur le PC, en laissant les voix, bruitages et sons de projets."""
import getpass, json, os, re, sqlite3, struct, subprocess, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import identifier, sources

SONS = {".m4a", ".mp3", ".flac", ".wav", ".ogg", ".opus", ".aac", ".aiff", ".wma"}
# Dossiers de programmes et de jeux : leurs sons ne sont pas de la musique à écouter.
JAMAIS = {"node_modules", "windows", "program files", "program files (x86)", "programdata", "appdata", "steamapps",
          "steamlibrary", "jeux", "games", "drive_c", "$recycle.bin", "system volume information", "recovery", "dist", "build"}
PROJET = {"package.json", "project.godot", "pubspec.yaml", "cargo.toml", "pyproject.toml", "requirements.txt", "composer.json"}
VOCAL = re.compile(r"whatsapp|\bptt\b|^aud-\d|^rec[_ -]?\d|enregistrement|recording|voice|vocal[_ -]?\d", re.I)
DOUTE = re.compile(r"(?<![^\W_])(live|amv|cover|nightcore|remix|karaoke|instru\w*|medley|slowed|sped up|8d|reverb|1 ?hour|tv (size|edit|ver\w*))(?![^\W_])|メドレー|ライブ|弾き語り", re.I)
CLIP = re.compile(r"music video|official|\bM/?V\b|lyric", re.I)
MINI, MAXI = 75, 900      # secondes
DEBUT, BLOC, SAUT = 110, 300, 248   # secondes écoutées ; taille comparée et décalage permis, en huitièmes de seconde environ


def lieux():
    """Le dossier personnel et les disques internes. Les clés USB et disques externes sont laissés tranquilles."""
    bases = [Path.home()]
    r = subprocess.run(["lsblk", "-J", "-o", "MOUNTPOINTS,HOTPLUG"], capture_output=True, text=True)
    racine = f"/run/media/{getpass.getuser()}/"

    def lire(l, externe=False):
        for d in l:
            e = externe or bool(d.get("hotplug"))
            bases.extend(Path(m) for m in d.get("mountpoints") or [] if m and not e and m.startswith((racine, "/mnt/", "/media/")))
            lire(d.get("children", []), e)
    try:
        lire(json.loads(r.stdout)["blockdevices"])
    except (ValueError, KeyError):
        pass
    return bases


def fichiers(bases, sauf):
    """Les fichiers audio, sans entrer dans les projets, les jeux ni la bibliothèque de Hibiki."""
    sauf = Path(sauf).resolve()
    for base in bases:
        for d, dossiers, noms in os.walk(base):
            if Path(d).resolve() == sauf or PROJET & {n.lower() for n in noms} or ".git" in dossiers:
                dossiers[:] = []
                continue
            dossiers[:] = sorted(x for x in dossiers if not x.startswith(".") and x.lower() not in JAMAIS)
            for n in sorted(noms):
                if os.path.splitext(n)[1].lower() in SONS and not VOCAL.search(n):
                    p = Path(d) / n
                    try:
                        s = p.stat()
                    except OSError:
                        continue
                    # Un fichier tout récent est peut-être encore en cours de copie.
                    if s.st_size > 800_000 and time.time() - s.st_mtime > 60:
                        yield p, s.st_size


def nommer(fiche, nom):
    """Artiste et titre propres, tirés des étiquettes ou d'un nom comme « Artiste - Titre » ou « Artiste「Titre」 »."""
    artiste = re.sub(r"\s*(-|\|)?\s*official( youtube( channel)?)?\s*$", "", fiche["artiste"], flags=re.I).split(";")[0].strip()
    titre = re.sub(r"\s+", " ", fiche["titre"].replace("⧸", "/")).strip()
    inconnu = artiste in ("", "Artiste inconnu")
    if not inconnu and not CLIP.search(titre) and not re.match(r"[^「]+「[^」]+」$", titre):
        # « Artiste - Titre » mis en entier dans le titre.
        a, _, t = titre.partition(" - ")
        return {**fiche, "artiste": artiste, "titre": t if t and sources.normal(a) == sources.normal(artiste) else titre}
    if inconnu and "_" in nom and " " not in nom:
        nom = nom.replace("_", " ")
    base = re.split(r"[｜|]", re.sub(r"\s+", " ", nom.replace("⧸", "/")) if inconnu else titre)[0]
    m = re.match(r"\s*([^(\[（【]*?)\s*[「『｢](.+?)[」』｣]", base) if not inconnu or CLIP.search(base) else None
    if m:
        a, t = m.groups()
    else:
        court = sources.sans_parentheses(base)
        a, sep, t = court.partition(" - ")
        if not sep and not inconnu:
            a, _, t = court.partition(" / ")
        if not t:
            a, t = "", court
        # « Titre / Artiste » : l'étiquette dit de quel côté est l'artiste.
        elif not inconnu and sources.normal(t) in sources.normal(artiste):
            a, t = t, a
    return {**fiche, "titre": t.strip() or titre, "artiste": a.strip() or artiste or "Artiste inconnu"}


def examiner(p):
    """(fiche, sûr) ou None si ce n'est pas une chanson. Sûr : on connaît l'artiste et rien ne sent la variante."""
    try:
        f = sources.lire_fichier(p)
    except sources.Erreur:
        return None
    if not MINI <= f["duree"] <= MAXI:
        return None
    douteux = DOUTE.search(f"{f['titre']} {p.stem}")
    f = nommer(f, p.stem)
    if douteux and douteux[0].casefold() not in f["titre"].casefold():
        f["titre"] += f" ({douteux[0]})"
    return f, f["artiste"] != "Artiste inconnu" and not douteux


def empreinte(p):
    """Empreinte du début du fichier, calculée sans gêner le reste du PC."""
    r = subprocess.run(["nice", "-n", "15", "fpcalc", "-raw", "-length", str(DEBUT), "-json", str(p)], capture_output=True, text=True)
    try:
        v = json.loads(r.stdout)["fingerprint"]
    except (ValueError, KeyError):
        v = []
    return struct.pack(f"<{len(v)}I", *(x & 0xffffffff for x in v))


def pareils(a, b):
    """Deux empreintes du même enregistrement, même si l'un commence jusqu'à 30 secondes plus tard."""
    if min(len(a), len(b)) < 4 * (SAUT + BLOC):
        return False
    grand, bloc = int.from_bytes(a, "little"), int.from_bytes(b[4 * SAUT:4 * (SAUT + BLOC)], "little")
    masque, limite = (1 << 32 * BLOC) - 1, identifier.SEUIL * 32 * BLOC
    return any(((grand >> 32 * s & masque) ^ bloc).bit_count() < limite for s in range(min(2 * SAUT, len(a) // 4 - BLOC) + 1))


def ouvrir(racine):
    db = sqlite3.connect(Path(racine) / ".hibiki/ordinateur.db", isolation_level=None, timeout=20)
    db.executescript("CREATE TABLE IF NOT EXISTS empreintes(chemin TEXT PRIMARY KEY, taille INTEGER, valeur BLOB);"
                     "CREATE TABLE IF NOT EXISTS vus(chemin TEXT PRIMARY KEY, taille INTEGER, etat TEXT, fiche TEXT);")
    return db


def douteux(racine):
    """Les fichiers à vérifier par l'utilisateur, s'ils existent encore."""
    db = ouvrir(racine)
    l = [{"chemin": c, **json.loads(f)} for c, f in db.execute("SELECT chemin,fiche FROM vus WHERE etat='doute' ORDER BY chemin")]
    db.close()
    return [x for x in l if os.path.exists(x["chemin"])]


def classer(racine, chemin, etat):
    db = ouvrir(racine)
    db.execute("UPDATE vus SET etat=? WHERE chemin=?", (etat, chemin))
    db.close()


class Recherche(threading.Thread):
    """Parcourt le PC une fois. Un fichier déjà vu n'est plus jamais proposé, même si sa copie a été supprimée."""
    def __init__(self, racine, connus, sur, fini):
        super().__init__(daemon=True)
        self.racine, self.connus, self.sur, self.fini, self.arret = Path(racine), connus, sur, fini, threading.Event()

    def run(self):
        bon = doutes = 0
        try:
            db = ouvrir(self.racine)
            vus = dict(db.execute("SELECT chemin,taille FROM vus"))
            neufs = [(p, t) for p, t in fichiers(lieux(), self.racine) if vus.get(str(p)) != t]
            for p, taille in neufs:
                if self.arret.is_set():
                    break
                x = examiner(p)
                etat = "non"
                if x:
                    fiche, sur = x
                    etat = "double" if self._double(db, p, fiche["duree"]) else "importe" if sur else "doute"
                    if self.arret.is_set():
                        break
                    if etat != "double":
                        self.connus.append((str(p), fiche["duree"]))
                db.execute("INSERT OR REPLACE INTO vus VALUES(?,?,?,?)", (str(p), taille, etat, json.dumps(x[0]) if x else ""))
                if etat == "importe":
                    bon += 1
                    self.sur(str(p), fiche)
                doutes += etat == "doute"
            db.close()
        except (OSError, sqlite3.Error) as e:
            print("recherche sur le PC :", repr(e))
        self.fini(bon, doutes)

    def _empreinte(self, db, garde, chemin):
        try:
            taille = os.path.getsize(chemin)
        except OSError:
            return b"", None
        if garde.get(chemin, (0,))[0] == taille:
            return garde[chemin][1], None
        v = empreinte(chemin)
        return v, (chemin, taille, v)

    def _double(self, db, p, duree):
        """Vrai si le même son est déjà dans la bibliothèque, ou parmi les fichiers trouvés avant."""
        if not hasattr(self, "garde"):
            self.garde = {c: (t, v) for c, t, v in db.execute("SELECT chemin,taille,valeur FROM empreintes")}
        proches = [c for c, d in self.connus if abs(d - duree) <= 35]
        oui, mienne = False, None
        with ThreadPoolExecutor(2) as e:
            for i, (v, neuf) in enumerate(e.map(lambda c: self._empreinte(db, self.garde, c) if not self.arret.is_set() else (b"", None), [str(p), *proches])):
                if neuf:
                    self.garde[neuf[0]] = neuf[1:]
                    db.execute("INSERT OR REPLACE INTO empreintes VALUES(?,?,?)", neuf)
                if i == 0:
                    mienne = v
                elif not oui:
                    oui = pareils(v, mienne)
        return oui
