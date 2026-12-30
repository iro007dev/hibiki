"""Bibliothèque : une base SQLite rangée à côté de la musique."""
import sqlite3, json, time
from pathlib import Path
from sources import nom_fichier

SCHEMA = """
CREATE TABLE IF NOT EXISTS morceaux(id INTEGER PRIMARY KEY, cle TEXT UNIQUE, titre TEXT, artiste TEXT,
  album TEXT, duree INTEGER, fichier TEXT, pochette TEXT, favori INTEGER DEFAULT 0,
  ajoute TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS playlists(id INTEGER PRIMARY KEY, nom TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS contenu(playlist INTEGER, cle TEXT, rang INTEGER, PRIMARY KEY(playlist, cle));
CREATE TABLE IF NOT EXISTS attente(cle TEXT PRIMARY KEY, piste TEXT);
CREATE TABLE IF NOT EXISTS ecoutes(id INTEGER PRIMARY KEY, cle TEXT, quand INTEGER, secondes INTEGER);
CREATE INDEX IF NOT EXISTS ecoutes_cle ON ecoutes(cle);
"""


class Bibliotheque:
    def __init__(self, racine):
        self.racine = Path(racine)
        (self.racine / ".hibiki").mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.racine / ".hibiki/bibliotheque.db", isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def morceaux(self, vue="tout", filtre=""):
        if vue.startswith("pl:"):
            q, p = ("SELECT m.*, (SELECT COUNT(*) FROM ecoutes e WHERE e.cle=m.cle) AS ecoutes FROM contenu c JOIN morceaux m ON m.cle=c.cle WHERE c.playlist=? "
                    "ORDER BY c.rang"), (int(vue[3:]),)
        else:
            q, p = "SELECT m.*, (SELECT COUNT(*) FROM ecoutes e WHERE e.cle=m.cle) AS ecoutes FROM morceaux m %s ORDER BY id DESC" % (
                "WHERE favori=1" if vue == "favoris" else ""), ()
        l = [dict(r) for r in self.db.execute(q, p)]
        mots = filtre.casefold().split()
        return [m for m in l if all(x in f"{m['titre']} {m['artiste']} {m['album']}".casefold() for x in mots)]

    def noter_ecoute(self, cle, secondes):
        return self.db.execute("INSERT INTO ecoutes(cle,quand,secondes) VALUES(?,?,?)", (cle, int(time.time()), secondes)).lastrowid

    def prolonger_ecoute(self, ligne, secondes):
        self.db.execute("UPDATE ecoutes SET secondes=? WHERE id=?", (secondes, ligne))

    def palmares(self, jours=0):
        """Les morceaux écoutés, du plus au moins joué. jours : 0 pour tout."""
        depuis = int(time.time()) - jours * 86400 if jours else 0
        return [dict(r) for r in self.db.execute(
            "SELECT m.*, COUNT(*) AS ecoutes, SUM(e.secondes) AS secondes FROM ecoutes e JOIN morceaux m ON m.cle=e.cle "
            "WHERE e.quand>=? GROUP BY m.id ORDER BY ecoutes DESC, secondes DESC", (depuis,))]

    def cles(self):
        return {r[0] for r in self.db.execute("SELECT cle FROM morceaux")}

    def ajouter(self, f):
        self.db.execute("INSERT OR REPLACE INTO morceaux(cle,titre,artiste,album,duree,fichier,pochette) "
                        "VALUES(:cle,:titre,:artiste,:album,:duree,:fichier,:pochette)", f)
        self.retirer_attente(f["cle"])
        for r in self.db.execute("SELECT playlist FROM contenu WHERE cle=?", (f["cle"],)).fetchall():
            self.exporter(r[0])

    def renommer(self, ancienne, f):
        """Applique le vrai nom d'un morceau, et le met dans la playlist de son artiste s'il n'est dans aucune."""
        self.db.execute("UPDATE morceaux SET cle=:cle,titre=:titre,artiste=:artiste,album=:album,fichier=:fichier,"
                        "pochette=:pochette WHERE id=:id", f)
        if f["cle"] != ancienne:
            self.db.execute("UPDATE OR IGNORE contenu SET cle=? WHERE cle=?", (f["cle"], ancienne))
            self.db.execute("UPDATE ecoutes SET cle=? WHERE cle=?", (f["cle"], ancienne))
            self.db.execute("DELETE FROM contenu WHERE cle=?", (ancienne,))
        dedans = [r[0] for r in self.db.execute("SELECT playlist FROM contenu WHERE cle=?", (f["cle"],))]
        if not dedans:
            for p in self.playlists():
                noms = [m["artiste"].split(",")[0] for m in self.morceaux(f"pl:{p['id']}")]
                if len(noms) >= 3 and set(noms) == {f["artiste"].split(",")[0]}:
                    dedans.append(p["id"])
                    self.db.execute("INSERT INTO contenu SELECT ?,?,MAX(rang)+1 FROM contenu WHERE playlist=?",
                                    (p["id"], f["cle"], p["id"]))
        for p in dedans:
            self.exporter(p)

    def favori(self, id_, oui):
        self.db.execute("UPDATE morceaux SET favori=? WHERE id=?", (int(oui), id_))

    def supprimer(self, id_):
        r = self.db.execute("SELECT cle FROM morceaux WHERE id=?", (id_,)).fetchone()
        if not r:
            return
        pls = [x[0] for x in self.db.execute("SELECT playlist FROM contenu WHERE cle=?", (r[0],))]
        self.db.execute("DELETE FROM contenu WHERE cle=?", (r[0],))
        self.db.execute("DELETE FROM morceaux WHERE id=?", (id_,))
        for p in pls:
            self.exporter(p)

    def playlists(self):
        return [dict(r) for r in self.db.execute(
            "SELECT p.id, p.nom, COUNT(m.id) AS nb FROM playlists p LEFT JOIN contenu c ON c.playlist=p.id "
            "LEFT JOIN morceaux m ON m.cle=c.cle GROUP BY p.id ORDER BY p.nom COLLATE NOCASE")]

    def creer_playlist(self, nom, cles):
        self.db.execute("INSERT OR IGNORE INTO playlists(nom) VALUES(?)", (nom,))
        p = self.db.execute("SELECT id FROM playlists WHERE nom=?", (nom,)).fetchone()[0]
        debut = self.db.execute("SELECT COALESCE(MAX(rang)+1,0) FROM contenu WHERE playlist=?", (p,)).fetchone()[0]
        self.db.executemany("INSERT OR IGNORE INTO contenu VALUES(?,?,?)",
                            [(p, c, debut + i) for i, c in enumerate(cles)])
        self.exporter(p)
        return p

    def playlists_de(self, cle):
        return [r[0] for r in self.db.execute("SELECT playlist FROM contenu WHERE cle=?", (cle,))]

    def mettre(self, p, cle):
        """Ajoute un morceau à la fin d'une playlist."""
        self.db.execute("INSERT OR IGNORE INTO contenu SELECT ?,?,COALESCE(MAX(rang)+1,0) FROM contenu WHERE playlist=?", (p, cle, p))
        self.exporter(p)

    def oter(self, p, cle):
        """Retire un morceau d'une playlist. Le morceau reste dans la bibliothèque."""
        self.db.execute("DELETE FROM contenu WHERE playlist=? AND cle=?", (p, cle))
        self.exporter(p)

    def supprimer_playlist(self, p):
        r = self.db.execute("SELECT nom FROM playlists WHERE id=?", (p,)).fetchone()
        if r:
            self._m3u(r[0]).unlink(missing_ok=True)
        self.db.execute("DELETE FROM contenu WHERE playlist=?", (p,))
        self.db.execute("DELETE FROM playlists WHERE id=?", (p,))

    def _m3u(self, nom):
        return self.racine / "Playlists" / f"{nom_fichier(nom)}.m3u8"

    def exporter(self, p):
        """Fichier .m3u8 à chemins relatifs, lisible par les lecteurs de téléphone."""
        nom = self.db.execute("SELECT nom FROM playlists WHERE id=?", (p,)).fetchone()[0]
        f = self._m3u(nom)
        f.parent.mkdir(exist_ok=True)
        f.write_text("#EXTM3U\n" + "".join(
            f"#EXTINF:{m['duree']},{m['artiste']} - {m['titre']}\n../{m['fichier']}\n"
            for m in self.morceaux(f"pl:{p}")))

    def attente(self):
        return [json.loads(r[0]) for r in self.db.execute("SELECT piste FROM attente ORDER BY rowid")]

    def mettre_attente(self, piste):
        self.db.execute("INSERT OR IGNORE INTO attente VALUES(?,?)", (piste["cle"], json.dumps(piste)))

    def retirer_attente(self, cle):
        self.db.execute("DELETE FROM attente WHERE cle=?", (cle,))
