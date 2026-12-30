#!/usr/bin/env python3
"""Hibiki 響 : télécharger sa musique et l'écouter hors ligne."""
import hashlib
import json, os, random, shutil, signal, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from PyQt6.QtCore import (QAbstractListModel, QByteArray, QFile, QFileSystemWatcher, QLockFile, QModelIndex,
                          QObject, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot)
from PyQt6.QtGui import QFontDatabase, QGuiApplication, QIcon
from PyQt6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuickControls2 import QQuickStyle

import couleurs as palettes
import miseajour
import identifier
import presence
import sources
import capot
import compteur
import decor
import trouveur
from bibliotheque import Bibliotheque
from mpris import Mpris, NOM

COULEURS = Path.home() / ".local/state/caelestia/scheme.json"
REGLAGES = Path.home() / ".config/hibiki/reglages.json"
DOSSIER = Path.home() / ".config/hibiki/dossier"  # une ligne : où ranger la musique


def dossier_musique():
    if os.environ.get("HIBIKI_DOSSIER"):
        return Path(os.environ["HIBIKI_DOSSIER"])
    try:
        d = Path(DOSSIER.read_text().strip()).expanduser()
    except OSError:
        d = Path()
    if not d.is_absolute():
        return Path.home() / "Musique/Hibiki"
    # Sans ce contrôle, un disque non monté ferait écrire sur la partition système.
    for base, n in (("/run/media", 5), ("/media", 4), ("/mnt", 3)):
        if d.is_relative_to(base) and not any(os.path.ismount(Path(*d.parts[:k])) for k in range(3, n + 1)):
            return None
    return d


class Liste(QAbstractListModel):
    """Liste de dictionnaires ; chaque ligne QML reçoit le sien dans « d »."""
    nombre = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.l = []

    def rowCount(self, _p=QModelIndex()):
        return len(self.l)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole: QByteArray(b"d")}

    def data(self, i, role):
        return self.l[i.row()] if i.isValid() and role == Qt.ItemDataRole.UserRole else None

    @pyqtProperty(int, notify=nombre)
    def count(self):
        return len(self.l)

    def remplacer(self, l):
        self.beginResetModel()
        self.l = l
        self.endResetModel()
        self.nombre.emit()

    def ajouter(self, d):
        self.inserer(len(self.l), d)

    def inserer(self, n, d):
        self.beginInsertRows(QModelIndex(), n, n)
        self.l.insert(n, d)
        self.endInsertRows()
        self.nombre.emit()

    def retirer(self, n):
        self.beginRemoveRows(QModelIndex(), n, n)
        del self.l[n]
        self.endRemoveRows()
        self.nombre.emit()

    def modifier(self, n, **k):
        self.l[n] = {**self.l[n], **k}
        self.dataChanged.emit(self.index(n), self.index(n))

    def rang(self, champ, v):
        return next((n for n, d in enumerate(self.l) if d[champ] == v), -1)


class Job:
    def __init__(self, piste):
        self.piste, self.annule, self.processus = piste, False, None

    def annuler(self):
        self.annule = True
        p = self.processus
        if p:
            p.terminate()


SOURCES_PAROLES = 3  # à augmenter quand on ajoute une source : tout est alors cherché à nouveau
SONS = {".m4a", ".mp3", ".flac", ".wav", ".ogg", ".opus", ".aac", ".aiff", ".wma", ".m4p"}


class Hibiki(QObject):
    couleursChange = pyqtSignal()
    morceauChange = pyqtSignal()
    parolesChange = pyqtSignal()
    _parolesRecues = pyqtSignal(str, str)
    _reconnu = pyqtSignal(int, object)
    etatChange = pyqtSignal()
    positionChange = pyqtSignal()
    modeChange = pyqtSignal()
    rechercheChange = pyqtSignal()
    playlistsChange = pyqtSignal()
    capotChange = pyqtSignal()
    discordChange = pyqtSignal()
    ecoutesChange = pyqtSignal()
    pcChange = pyqtSignal()
    _trouve = pyqtSignal(str, object)
    _parcouru = pyqtSignal(int, int)
    vueChange = pyqtSignal()
    enteteChange = pyqtSignal()
    fondChange = pyqtSignal()
    enCoursChange = pyqtSignal()
    message = pyqtSignal(str)
    montrer = pyqtSignal()
    quitter = pyqtSignal()
    _resultat = pyqtSignal(int, object, str)
    _progres = pyqtSignal(str, str, float)
    _termine = pyqtSignal(str, object, str)

    def __init__(self, racine):
        super().__init__()
        self.racine, self.bib = racine, Bibliotheque(racine)
        self._biblio, self._resultats, self._telech = Liste(self), Liste(self), Liste(self)
        self._vue, self._filtre = "tout", ""
        self._cherche, self._titre_res, self._note, self._erreur, self._num = False, "", "", "", 0
        self.jobs, self.file, self.ordre, self.pos_file = {}, [], [], -1
        self.morceau, self._paroles, self._ligne = None, [], -1
        self._alea, self._rep = False, 0
        self.pool = ThreadPoolExecutor(2)
        self.pool_pc = ThreadPoolExecutor(2)  # les fichiers du PC n'attendent pas derrière internet
        self._resultat.connect(self._recu)
        self._progres.connect(self._avance)
        self._termine.connect(self._fini)
        self._parolesRecues.connect(self._paroles_recues)
        self._cherche_paroles, self._arret = False, threading.Event()
        self._reconnu.connect(self._ranger)
        self._soin, self._presse = None, False
        QTimer.singleShot(8000, self._soigner)
        self._recherche_pc, self._demande_pc = None, False
        self._trouve.connect(self._importer_trouve)
        self._parcouru.connect(self._pc_fini)

        r = {}
        try:
            r = json.loads(REGLAGES.read_text())
        except (OSError, ValueError):
            pass
        (racine / ".hibiki/fonds").mkdir(exist_ok=True)
        self._fond = r.get("fond")
        if self._fond is None:
            self._fond = next((f["nom"] for f in self.fonds if f["nom"].startswith("cassette")), "")
        self._pc_seul = bool(r.get("pc", True))
        self._tour_pc = QTimer(self, interval=600000, timeout=self._tour)
        self._tour_pc.start()
        QTimer.singleShot(15000, self._tour)
        self.compteur = compteur.Compteur(self.bib, self._compte)
        self.discord, self._sur_discord = presence.Presence(), bool(r.get("discord", True))
        self._dire_discord = QTimer(self, singleShot=True, interval=1200, timeout=self._discord)
        self.garde = capot.Veille(bool(r.get("capot", True)), self)
        self.periph = QMediaDevices(self)
        self.sortie = QAudioOutput(self)
        self.sortie.setVolume(float(r.get("volume", .8)))
        self.periph.audioOutputsChanged.connect(self._sorties)
        self.garde.alerte.connect(self._proteger)
        self.lecteur = QMediaPlayer(self)
        self.lecteur.setAudioOutput(self.sortie)
        self.lecteur.playbackStateChanged.connect(self._etat)
        self.lecteur.positionChanged.connect(self._position)
        self.lecteur.durationChanged.connect(lambda _d: self.mpris.change("Metadata"))
        self.lecteur.mediaStatusChanged.connect(self._statut)
        self.lecteur.errorOccurred.connect(lambda _e, t: self.message.emit("Lecture impossible : " + t))
        self.mpris = Mpris(self)

        self._couleurs, self._palettes = {}, {}
        self.veille = QFileSystemWatcher([str(COULEURS.parent)] if COULEURS.parent.is_dir() else [], self)
        self.veille.directoryChanged.connect(lambda _p: QTimer.singleShot(200, self._lire_couleurs))
        self._lire_couleurs()
        self._recharger()
        for p in self.bib.attente():
            self._demarrer(p)

    # ----- couleurs : celles de l'image choisie, sinon celles du bureau -----
    def _palette(self, f):
        """Palette de l'image, gardée sur le disque car la calculer prend jusqu'à une seconde."""
        cache = self.racine / ".hibiki/palettes.json"
        if not self._palettes:
            try:
                self._palettes = json.loads(cache.read_text())
            except (OSError, ValueError):
                pass
        cle = f"{f.name}:{f.stat().st_mtime_ns}:2"
        if cle not in self._palettes:
            p = palettes.palette(f)
            if not p:
                return None
            self._palettes[cle] = p
            cache.write_text(json.dumps(self._palettes))
        return self._palettes[cle]

    def _lire_couleurs(self):
        try:
            c = {k: "#" + v for k, v in json.loads(COULEURS.read_text())["colours"].items()}
        except (OSError, ValueError, KeyError):
            c = palettes.SECOURS
        f = self.racine / ".hibiki/fonds" / self._fond
        if self._fond and f.is_file():
            c = self._palette(f) or c
        if c != self._couleurs:
            self._couleurs = c
            self.couleursChange.emit()

    couleurs = pyqtProperty("QVariantMap", lambda s: s._couleurs, notify=couleursChange)

    # ----- images de fond -----
    @pyqtProperty("QVariantList", notify=fondChange)
    def fonds(self):
        d = self.racine / ".hibiki/fonds"
        return [{"nom": f.name, "image": QUrl.fromLocalFile(str(f)).toString()} for f in sorted(d.iterdir())
                if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")]

    @pyqtProperty(str, notify=fondChange)
    def fond(self):
        f = self.racine / ".hibiki/fonds" / self._fond
        return QUrl.fromLocalFile(str(f)).toString() if self._fond and f.is_file() else ""

    @pyqtSlot(str)
    def choisirFond(self, nom):
        self._fond = nom
        self._lire_couleurs()
        self.fondChange.emit()
        self._sauver()

    @pyqtSlot()
    def ouvrirFonds(self):
        from PyQt6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.racine / ".hibiki/fonds")))

    def _sauver(self):
        REGLAGES.parent.mkdir(parents=True, exist_ok=True)
        REGLAGES.write_text(json.dumps({"volume": round(self.volume, 2), "fond": self._fond, "capot": self.garde.permis,
                                        "discord": self._sur_discord, "pc": self._pc_seul}))

    # ----- bibliothèque -----
    biblio = pyqtProperty(QObject, lambda s: s._biblio, constant=True)
    resultats = pyqtProperty(QObject, lambda s: s._resultats, constant=True)
    telechargements = pyqtProperty(QObject, lambda s: s._telech, constant=True)
    playlists = pyqtProperty("QVariantList", lambda s: s._decorees(), notify=playlistsChange)
    vue = pyqtProperty(str, lambda s: s._vue, notify=vueChange)
    dossier = pyqtProperty(str, lambda s: str(s.racine), constant=True)

    def _decorees(self):
        """Les playlists avec leur décor, tiré de leurs pochettes."""
        l, tons = self.bib.playlists(), []
        for p in l:
            d = decor.decor(self.racine, self.bib.morceaux(f"pl:{p['id']}"), tons)
            if d["ton"] is not None:
                tons.append(d["ton"])
            d["images"] = [QUrl.fromLocalFile(str(self.racine / x)).toString() for x in d["images"]]
            p["decor"] = d
        return l

    def _habiller(self, m):
        return {**m, "image": QUrl.fromLocalFile(str(self.racine / m["pochette"])).toString() if m["pochette"] else "",
                "uri": QUrl.fromLocalFile(str(self.racine / m["fichier"])).toString()}

    @pyqtProperty("QVariantMap", notify=enteteChange)
    def entete(self):
        """Ce que montre le haut de la page : nombre de morceaux, durée, une pochette par album."""
        l, vus, images = self.bib.morceaux(self._vue), set(), []
        for m in l:
            album = (m["artiste"], m["album"] or m["titre"])
            if m["pochette"] and album not in vus and len(images) < 6:
                vus.add(album)
                images.append(self._habiller(m)["image"])
        mn = round(sum(m["duree"] or 0 for m in l) / 60)
        duree = f"{mn // 60} h {mn % 60:02}" if mn >= 60 else f"{mn} min"
        return {"images": images, "texte": f"{len(l)} morceau{'x' if len(l) > 1 else ''}  ·  {duree}" if l else ""}

    def _recharger(self):
        self._biblio.remplacer([self._habiller(m) for m in self.bib.morceaux(self._vue, self._filtre)])

    @pyqtSlot(str)
    def voir(self, vue):
        self._vue, self._filtre = vue, ""
        self.vueChange.emit()
        self._recharger()
        self.enteteChange.emit()

    @pyqtSlot(str)
    def filtrer(self, t):
        self._filtre = t
        self._recharger()

    @pyqtSlot(int)
    def aimer(self, id_):
        n = self._biblio.rang("id", id_)
        source = self._biblio.l[n] if n >= 0 else self.morceau
        oui = 0 if source["favori"] else 1
        self.bib.favori(id_, oui)
        if n >= 0:
            self._biblio.modifier(n, favori=oui)
        if self.morceau and self.morceau["id"] == id_:
            self.morceau = {**self.morceau, "favori": oui}
            self.morceauChange.emit()
        self.file = [{**m, "favori": oui} if m["id"] == id_ else m for m in self.file]

    @pyqtSlot(int)
    def supprimer(self, id_):
        n = self._biblio.rang("id", id_)
        if n < 0:
            return
        m = self._biblio.l[n]
        f = self.racine / m["fichier"]
        if f.exists() and not QFile.moveToTrash(str(f))[0]:
            self.message.emit("Impossible de mettre ce fichier à la corbeille.")
            return
        for ext in (".lrc", ".txt"):
            if f.with_suffix(ext).exists():
                QFile.moveToTrash(str(f.with_suffix(ext)))
        if self.morceau and self.morceau["id"] == id_:
            self.lecteur.stop()
            self.lecteur.setSource(QUrl())
            self._poser(None)
        self.file = [x for x in self.file if x["id"] != id_]
        if self.morceau:
            self.pos_file = next((i for i, x in enumerate(self.file) if x["id"] == self.morceau["id"]), -1)
        self.bib.supprimer(id_)
        self._biblio.retirer(n)
        self.enteteChange.emit()
        self._marquer()
        self.playlistsChange.emit()
        self.message.emit(f"« {m['titre']} » est à la corbeille.")

    def _cle(self, id_):
        return next((m["cle"] for m in self.bib.morceaux() if m["id"] == id_), None)

    @pyqtSlot(int, result="QVariantList")
    def playlistsDe(self, id_):
        return self.bib.playlists_de(self._cle(id_))

    @pyqtSlot(result="QVariantList")
    def toutesLesChansons(self):
        return [{k: m[k] for k in ("id", "titre", "artiste", "album", "image")} for m in map(self._habiller, self.bib.morceaux())]

    @pyqtSlot(int, result="QVariantList")
    def chansonsDe(self, p):
        return [m["id"] for m in self.bib.morceaux(f"pl:{p}")]

    @pyqtSlot(int, int, bool)
    def classer(self, id_, p, dedans):
        """Met un morceau dans une playlist, ou l'en retire. Le fichier ne bouge pas."""
        cle = self._cle(id_)
        nom = next((x["nom"] for x in self.bib.playlists() if x["id"] == p), None)
        if not cle or nom is None:
            return
        (self.bib.mettre if dedans else self.bib.oter)(p, cle)
        if self._vue == f"pl:{p}":
            n = self._biblio.rang("id", id_)
            if dedans:
                self._recharger()
            elif n >= 0:
                self._biblio.retirer(n)
            self.enteteChange.emit()
        self.playlistsChange.emit()
        self.message.emit(f"Ajouté à « {nom} »." if dedans else f"Retiré de « {nom} ». Le morceau reste dans Ma musique.")

    @pyqtSlot(str, result=int)
    def creerPlaylist(self, nom):
        """Crée une playlist vide et renvoie son numéro. Si le nom existe déjà, renvoie celle qui le porte."""
        nom = " ".join(nom.split())
        if not nom:
            return 0
        p = next((x["id"] for x in self.bib.playlists() if x["nom"].casefold() == nom.casefold()), None)
        if p is None:
            p = self.bib.creer_playlist(nom, [])
            self.playlistsChange.emit()
        else:
            self.message.emit(f"« {nom} » existe déjà.")
        return p

    @pyqtSlot(int, str)
    def nouvellePlaylist(self, id_, nom):
        """Crée une playlist avec ce morceau. Si le nom existe déjà, le morceau y est ajouté."""
        nom = " ".join(nom.split())
        if not nom or not self._cle(id_):
            return
        p = next((x["id"] for x in self.bib.playlists() if x["nom"].casefold() == nom.casefold()), None)
        self.classer(id_, self.bib.creer_playlist(nom, []) if p is None else p, True)

    @pyqtSlot(int)
    def supprimerPlaylist(self, p):
        self.bib.supprimer_playlist(p)
        self.voir("tout")
        self.playlistsChange.emit()

    @pyqtSlot()
    def ouvrirDossier(self):
        from PyQt6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.racine)))

    # ----- recherche -----
    recherche = pyqtProperty(bool, lambda s: s._cherche, notify=rechercheChange)
    titreResultats = pyqtProperty(str, lambda s: s._titre_res, notify=rechercheChange)
    noteResultats = pyqtProperty(str, lambda s: s._note, notify=rechercheChange)
    erreurRecherche = pyqtProperty(str, lambda s: s._erreur, notify=rechercheChange)

    @pyqtSlot(str, str)
    def chercher(self, texte, source):
        if not texte.strip():
            return
        self._num += 1
        num = self._num
        self._cherche, self._erreur, self._note, self._titre_res = True, "", "", ""
        self._resultats.remplacer([])
        self.rechercheChange.emit()

        def travail():
            try:
                self._resultat.emit(num, sources.chercher(texte, source), "")
            except sources.Erreur as e:
                self._resultat.emit(num, None, str(e))
            except Exception as e:
                self._resultat.emit(num, None, f"Problème inattendu : {e}")
        threading.Thread(target=travail, daemon=True).start()

    def _recu(self, num, r, err):
        if num != self._num:
            return
        self._cherche = False
        self._erreur = err or ("" if r["pistes"] else "Rien trouvé. Essaie avec le nom de l'artiste et le titre.")
        if r:
            vus = set()
            uniques = [p for p in r["pistes"] if not (p["cle"] in vus or vus.add(p["cle"]))]
            self._titre_res, self._note = r["titre"], r["note"]
            self._resultats.remplacer([{**p, "etat": ""} for p in uniques])
            self._marquer()
        self.rechercheChange.emit()

    def _marquer(self):
        """Montre dans les résultats ce qui est déjà là ou en route."""
        la = self.bib.cles()
        etats = {d["cle"]: d["etat"] for d in self._telech.l}
        for n, p in enumerate(self._resultats.l):
            e = "fini" if p["cle"] in la else etats.get(p["cle"], "")
            e = "" if e == "fini" and p["cle"] not in la else e
            if e != p["etat"]:
                self._resultats.modifier(n, etat=e)

    # ----- téléchargements -----
    enCours = pyqtProperty(int, lambda s: len(s.jobs), notify=enCoursChange)

    @pyqtSlot(str)
    def telecharger(self, cle):
        n = self._resultats.rang("cle", cle)
        if n >= 0:
            self._demarrer({k: v for k, v in self._resultats.l[n].items() if k != "etat"})

    @pyqtSlot()
    def toutTelecharger(self):
        pistes = [{k: v for k, v in p.items() if k != "etat"} for p in self._resultats.l]
        if self._titre_res:
            self.bib.creer_playlist(self._titre_res, [p["cle"] for p in pistes])
            self.playlistsChange.emit()
        for p in pistes:
            self._demarrer(p)

    @pyqtSlot("QVariantList")
    def importer(self, urls):
        """Range des fichiers du disque dans la bibliothèque. L'original n'est pas touché."""
        chemins, refus, deja, bon = [], [], 0, 0
        for u in urls:
            p = Path(QUrl(u).toLocalFile())
            chemins += sorted(x for x in p.rglob("*") if x.suffix.lower() in SONS) if p.is_dir() else [p]
        for p in chemins:
            try:
                fiche = sources.lire_fichier(p)
            except sources.Erreur as e:
                refus.append(f"{p.name} : {e}")
                continue
            if self._importer_un(p, fiche):
                bon += 1
            else:
                deja += 1
        s = [f"{bon} morceau{'x' if bon > 1 else ''} en cours d'import"] if bon else []
        s += [f"{deja} déjà là"] if deja else []
        s += [refus[0] if len(refus) == 1 else f"{len(refus)} fichiers illisibles ou protégés"] if refus else []
        self.message.emit(" · ".join(s) or "Aucune musique trouvée ici.")

    def _importer_un(self, p, fiche):
        attendue = sources.meme_morceau(fiche, [x for x in self.bib.attente() if x["cle"] not in self.jobs])
        cle = "fichier:" + hashlib.sha1(f"{p.name}:{p.stat().st_size}".encode()).hexdigest()[:16]
        piste = {"cle": cle, "vignette": "", **fiche, **(attendue or {}), "site": "fichier", "url": str(p)}
        if piste["cle"] in self.bib.cles() or piste["cle"] in self.jobs:
            return False
        self.bib.retirer_attente(piste["cle"])
        self._demarrer(piste)
        return True

    # ----- les chansons déjà sur le PC -----
    pcSeul = pyqtProperty(bool, lambda s: s._pc_seul, notify=pcChange)
    pcCherche = pyqtProperty(bool, lambda s: s._recherche_pc is not None, notify=pcChange)
    pcDouteux = pyqtProperty("QVariantList", lambda s: trouveur.douteux(s.racine), notify=pcChange)

    def _tour(self):
        if self._pc_seul:
            self._parcourir()

    def _parcourir(self):
        if self._recherche_pc or not shutil.which("fpcalc"):
            return
        connus = [(str(self.racine / m["fichier"]), m["duree"]) for m in self.bib.morceaux()]
        self._recherche_pc = trouveur.Recherche(self.racine, connus, self._trouve.emit, self._parcouru.emit)
        self._recherche_pc.start()
        self.pcChange.emit()

    @pyqtSlot()
    def chercherSurPc(self):
        self._demande_pc = True
        self._parcourir()

    @pyqtSlot()
    def basculerPc(self):
        self._pc_seul = not self._pc_seul
        self._sauver()
        if self._pc_seul:
            self._parcourir()
        elif self._recherche_pc:
            self._recherche_pc.arret.set()
        self.pcChange.emit()

    def _importer_trouve(self, chemin, fiche):
        if Path(chemin).exists():
            self._importer_un(Path(chemin), fiche)

    def _pc_fini(self, bon, doutes):
        self._recherche_pc = None
        s = [f"{bon} chanson{'s' if bon > 1 else ''} trouvée{'s' if bon > 1 else ''} sur le PC"] if bon else []
        s += [f"{doutes} à vérifier dans « Importer »"] if doutes else []
        if s or self._demande_pc:
            self.message.emit(" · ".join(s) or "Aucune nouvelle chanson sur le PC.")
        self._demande_pc = False
        self.pcChange.emit()

    @pyqtSlot(str, bool)
    def trancher(self, chemin, garder):
        """Un fichier douteux : l'importer, ou ne plus le proposer."""
        x = next((x for x in trouveur.douteux(self.racine) if x["chemin"] == chemin), None)
        if x and garder:
            self._importer_un(Path(chemin), {k: v for k, v in x.items() if k != "chemin"})
        trouveur.classer(self.racine, chemin, "importe" if garder else "non")
        self.pcChange.emit()

    def _demarrer(self, piste):
        cle = piste["cle"]
        if cle in self.jobs:
            return
        if cle in self.bib.cles():
            self.bib.retirer_attente(cle)
            return
        self.bib.mettre_attente(piste)
        n = self._telech.rang("cle", cle)
        if n >= 0:
            self._telech.retirer(n)
        self._telech.ajouter({**piste, "etat": "attente", "part": 0.0, "erreur": ""})
        job = self.jobs[cle] = Job(piste)

        def travail():
            if job.annule:
                return self._termine.emit(cle, None, "annule")
            try:
                # YouTube freine ou internet coupe : on patiente avant d'insister.
                freins, coupures = 2, 60
                while True:
                    try:
                        f = sources.telecharger(piste, self.racine, job, lambda e, p: self._progres.emit(cle, e, p))
                        break
                    except sources.Erreur as e:
                        if "vérification" in str(e) and freins:
                            freins, attendre = freins - 1, 90
                        elif "Pas de connexion" in str(e) and coupures:
                            coupures, attendre = coupures - 1, 30
                        else:
                            raise
                        self._progres.emit(cle, "pause", 0)
                        for _ in range(attendre):
                            if job.annule:
                                raise sources.Annule
                            time.sleep(1)
                self._termine.emit(cle, f, "")
            except sources.Annule:
                self._termine.emit(cle, None, "annule")
            except sources.Erreur as e:
                self._termine.emit(cle, None, "annule" if job.annule else str(e))
            except Exception as e:
                self._termine.emit(cle, None, f"Problème inattendu : {e}")
        (self.pool_pc if piste.get("site") == "fichier" else self.pool).submit(travail)
        self.enCoursChange.emit()
        self._marquer()

    def _avance(self, cle, etat, part):
        n = self._telech.rang("cle", cle)
        if n >= 0:
            change = self._telech.l[n]["etat"] != etat
            self._telech.modifier(n, etat=etat, part=part)
            if change:
                self._marquer()

    def _fini(self, cle, fiche, err):
        self.jobs.pop(cle, None)
        n = self._telech.rang("cle", cle)
        if fiche:
            self.bib.ajouter(fiche)
            if not fiche["cle"].startswith("apple:"):
                self._presse = True  # un nouveau venu passe avant les paroles
                QTimer.singleShot(1000, self._soigner)
            elif self._sans_paroles(fiche):
                QTimer.singleShot(1000, self._soigner)
            self._montrer_nouveau(cle)
            self.enteteChange.emit()
            self.playlistsChange.emit()
            if n >= 0:
                self._telech.modifier(n, etat="fini", part=1.0, titre=fiche["titre"], artiste=fiche["artiste"])
        elif err == "annule":
            self.bib.retirer_attente(cle)
            if n >= 0:
                self._telech.retirer(n)
        elif n >= 0:
            # Reste en attente dans la base : repris au prochain lancement.
            self._telech.modifier(n, etat="erreur", erreur=err)
        self.enCoursChange.emit()
        self._marquer()

    def _montrer_nouveau(self, cle):
        """Ajoute le morceau en tête sans recharger la liste, pour ne pas perdre le défilement."""
        if self._vue == "favoris" or self._biblio.rang("cle", cle) >= 0:
            return
        m = next((m for m in self.bib.morceaux(self._vue, self._filtre) if m["cle"] == cle), None)
        if m and self._vue == "tout":
            self._biblio.inserer(0, self._habiller(m))
        elif m:
            self._biblio.ajouter(self._habiller(m))

    @pyqtSlot(str)
    def annuler(self, cle):
        if cle in self.jobs:
            self.jobs[cle].annuler()
            return
        self.bib.retirer_attente(cle)
        n = self._telech.rang("cle", cle)
        if n >= 0:
            self._telech.retirer(n)
        self._marquer()

    @pyqtSlot(str)
    def reessayer(self, cle):
        n = self._telech.rang("cle", cle)
        if n >= 0:
            self._demarrer({k: v for k, v in self._telech.l[n].items() if k not in ("etat", "part", "erreur")})

    @pyqtSlot()
    def nettoyerFinis(self):
        self._telech.remplacer([d for d in self._telech.l if d["etat"] != "fini"])

    # ----- lecture -----
    enLecture = pyqtProperty("QVariantMap", lambda s: s.morceau or {}, notify=morceauChange)
    paroles = pyqtProperty("QVariantList", lambda s: s._paroles, notify=parolesChange)
    calees = pyqtProperty(bool, lambda s: bool(s._paroles) and s._paroles[0]["t"] >= 0, notify=parolesChange)
    chercheParoles = pyqtProperty(bool, lambda s: s._cherche_paroles, notify=parolesChange)
    ligne = pyqtProperty(int, lambda s: s._ligne, notify=positionChange)
    position = pyqtProperty(int, lambda s: s.lecteur.position(), notify=positionChange)

    @pyqtProperty(bool, notify=etatChange)
    def joue(self):
        return self.lecteur.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    @pyqtProperty(bool, notify=modeChange)
    def aleatoire(self):
        return self._alea

    @pyqtProperty(int, notify=modeChange)
    def repetition(self):
        return self._rep

    @repetition.setter
    def repetition(self, v):
        self._rep = v
        self.modeChange.emit()
        self.mpris.change("LoopStatus")

    @pyqtProperty(float, notify=modeChange)
    def volume(self):
        return self.sortie.volume()

    @volume.setter
    def volume(self, v):
        self.sortie.setVolume(max(0.0, min(1.0, v)))
        self.modeChange.emit()
        self.mpris.change("Volume")

    @pyqtSlot(int)
    def jouer(self, id_):
        """Lance un morceau ; la liste affichée devient la file."""
        n = self._biblio.rang("id", id_)
        if n < 0:
            return
        self._lancer(self._biblio.l, n)

    def _lancer(self, liste, n):
        self.file, self.pos_file = list(liste), n
        self.ordre = [m["id"] for m in self.file]
        if self._alea:
            self._melanger()
        self._charger()

    @pyqtSlot(bool)
    def toutJouer(self, melange):
        if not self._biblio.l:
            return
        if melange != self._alea:
            self.basculerAleatoire()
        self.jouer((random.choice(self._biblio.l) if melange else self._biblio.l[0])["id"])

    def _melanger(self):
        m = self.file.pop(self.pos_file)
        random.shuffle(self.file)
        self.file.insert(0, m)
        self.pos_file = 0

    def _poser(self, m):
        self.morceau = m
        self.compteur.nouveau(m)
        self._lire_paroles()
        self.morceauChange.emit()
        self.positionChange.emit()
        self._dire_discord.start()
        self.mpris.change("Metadata", "PlaybackStatus", "CanPlay", "CanPause", "CanGoNext", "CanGoPrevious", "CanSeek")

    def _charger(self):
        m = self.file[self.pos_file]
        if not (self.racine / m["fichier"]).exists():
            self.message.emit(f"Le fichier de « {m['titre']} » a disparu du disque.")
            return
        self.lecteur.setSource(QUrl(m["uri"]))
        self._poser(m)
        self.lecteur.play()

    @pyqtSlot()
    def basculer(self):
        self.pause() if self.joue else self.lire()

    @pyqtSlot()
    def lire(self):
        if self.morceau:
            self.lecteur.play()
        else:
            self.toutJouer(self._alea)

    @pyqtSlot()
    def pause(self):
        self.lecteur.pause()

    @pyqtSlot()
    def suivant(self):
        if not self.file:
            return
        if self.pos_file + 1 >= len(self.file):
            if not self._rep:
                self.lecteur.stop()
                return
            self.pos_file = -1
        self.pos_file += 1
        self._charger()

    @pyqtSlot()
    def precedent(self):
        if not self.file:
            return
        if self.lecteur.position() > 4000 or self.pos_file <= 0:
            return self.aller(0)
        self.pos_file -= 1
        self._charger()

    @pyqtSlot(int)
    def aller(self, ms):
        self.lecteur.setPosition(ms)
        self.mpris.saut(ms)
        self._dire_discord.start()

    @pyqtSlot()
    def basculerAleatoire(self):
        self._alea = not self._alea
        if self.file and self.morceau:
            if self._alea:
                self._melanger()
            else:
                self.file.sort(key=lambda m: self.ordre.index(m["id"]))
                self.pos_file = next((i for i, m in enumerate(self.file) if m["id"] == self.morceau["id"]), 0)
        self.modeChange.emit()
        self.mpris.change("Shuffle")

    @pyqtSlot()
    def changerRepetition(self):
        self.repetition = (self._rep + 1) % 3

    def _etat(self, _e):
        self.etatChange.emit()
        self.garde.joue(self.lecteur.playbackState() == QMediaPlayer.PlaybackState.PlayingState)
        self.mpris.change("PlaybackStatus")
        self._dire_discord.start()

    # ----- Discord -----
    discordPret = pyqtProperty(bool, lambda s: bool(s.discord.appli), constant=True)
    surDiscord = pyqtProperty(bool, lambda s: s._sur_discord, notify=discordChange)

    def _discord(self):
        """En pause ou décoché, rien n'est affiché."""
        self.discord.montrer(self.morceau if self.joue and self._sur_discord else None, self.lecteur.position())

    @pyqtSlot()
    def basculerDiscord(self):
        self._sur_discord = not self._sur_discord
        self._sauver()
        self.discordChange.emit()
        self._discord()

    # ----- veille -----
    capot = pyqtProperty(bool, lambda s: s.garde.permis, notify=capotChange)

    def _sorties(self):
        """Suit la sortie du système. Si le casque Bluetooth utilisé a disparu, pause : sinon tout sort des haut-parleurs."""
        avant = bytes(self.sortie.device().id())
        if avant.startswith(b"bluez_") and avant not in [bytes(d.id()) for d in QMediaDevices.audioOutputs()] and self.joue:
            self.pause()
            self.message.emit("Casque déconnecté : musique en pause.")
        self.sortie.setDevice(QMediaDevices.defaultAudioOutput())

    def _proteger(self, raison):
        self.pause()
        # Capot fermé, personne ne voit la fenêtre : la notification attend l'ouverture.
        try:
            subprocess.Popen(["notify-send", "-a", "Hibiki", "-u", "critical", "Musique mise en pause", raison])
        except OSError:
            pass

    @pyqtSlot()
    def basculerCapot(self):
        self.garde.permettre(not self.garde.permis)
        self._sauver()
        self.capotChange.emit()

    @pyqtSlot()
    def eteindreEcran(self):
        # Un délai, sinon le mouvement de la souris après le clic rallume aussitôt.
        def noir():
            if not self.garde.eteindre():
                self.message.emit("Impossible d'éteindre l'écran.")
        QTimer.singleShot(1500, noir)

    # ----- paroles manquantes -----
    def _sans_paroles(self, m):
        f = self.racine / m["fichier"]
        return f.exists() and not (f.with_suffix(".lrc").exists() or f.with_suffix(".txt").exists())

    def _soigner(self):
        """En arrière-plan : reconnaît les morceaux mal nommés, puis cherche les paroles qui manquent.
        Un échec est retenté un mois plus tard."""
        if self._soin and self._soin.is_alive():
            return QTimer.singleShot(4000, self._soigner)
        self._presse = False
        journal = self.racine / ".hibiki/paroles.json"
        try:
            essais = json.loads(journal.read_text())
        except (OSError, ValueError):
            essais = {}
        ancien = lambda cle: time.time() - essais.get(cle, 0) > 30 * 86400
        # Avec le titre : si le morceau change de nom, ses paroles sont cherchées à nouveau.
        cherchee = lambda m: f"{m['cle']}|{m['titre']}|{SOURCES_PAROLES}"
        tous = self.bib.morceaux()
        # Les clés « apple: » viennent du catalogue officiel : leur nom est déjà le bon.
        flous = [m for m in tous if not m["cle"].startswith("apple:") and ancien("nom:" + m["cle"])]
        flous.sort(key=lambda m: not m["cle"].startswith("fichier:"))
        connus = {}
        for m in tous:
            if m["cle"].startswith("apple:"):
                connus.setdefault(m["artiste"].split(",")[0], m["cle"][6:])
        noms_flous = {m["id"] for m in flous}
        liste = [m for m in tous if m["id"] not in noms_flous and self._sans_paroles(m) and ancien(cherchee(m))]

        def reconnaitre(m):
            f = self.racine / m["fichier"]
            try:
                fiche = identifier.trouver(f, m["titre"], m["artiste"], m["duree"], list(connus.values()), not m["cle"].startswith("fichier:"))
                if fiche:
                    prets = identifier.reecrire(f, fiche, self.racine / f".hibiki/en-cours/nom_{m['id']}")
                    return self._reconnu.emit(m["id"], (fiche, *prets))
            except sources.Occupe:
                return
            except (OSError, sources.Erreur) as e:
                print("identification :", m["titre"], repr(e), file=sys.stderr)
            essais["nom:" + m["cle"]] = time.time()
            journal.write_text(json.dumps(essais))
            if self._sans_paroles(m) and ancien(cherchee(m)):
                liste.append(m)

        def travail():
            for m in flous:
                if self._arret.wait(1):
                    return
                reconnaitre(m)
            attente = 60
            while liste and not self._presse and not self._arret.wait(3):
                m = liste[0]
                try:
                    texte, genre = sources.toutes_paroles(m["artiste"], m["titre"], m["duree"], 3, self.racine / m["fichier"])
                except sources.Occupe:
                    if self._arret.wait(attente):
                        return
                    attente = min(attente * 2, 1800)
                    continue
                attente = 60
                liste.pop(0)
                if texte:
                    self._ecrire_paroles(m, texte, genre)
                else:
                    essais[cherchee(m)] = time.time()
                    journal.write_text(json.dumps(essais))
        if liste or flous:
            self._soin = threading.Thread(target=travail, daemon=True)
            self._soin.start()

    def _ranger(self, id_, recu):
        """Donne à un morceau reconnu son vrai nom, sa place sur le disque et dans la playlist de l'artiste."""
        fiche, pret, image = recu
        m = next((x for x in self.bib.morceaux() if x["id"] == id_), None)
        vieux = self.racine / m["fichier"] if m else None
        if not m or not vieux.exists():
            return shutil.rmtree(pret.parent, ignore_errors=True)
        joue = self.morceau and self.morceau["id"] == id_
        if m["cle"].startswith("fichier:") and fiche["cle"] in self.bib.cles() and not (joue or m["favori"] or self.bib.playlists_de(m["cle"])):
            # Un fichier importé qui est en fait une chanson déjà là : sa copie part à la corbeille.
            if QFile.moveToTrash(str(vieux))[0]:
                shutil.rmtree(pret.parent, ignore_errors=True)
                for ext in (".lrc", ".txt"):
                    if vieux.with_suffix(ext).exists():
                        QFile.moveToTrash(str(vieux.with_suffix(ext)))
                self.file = [x for x in self.file if x["id"] != id_]
                if self.morceau:
                    self.pos_file = next((i for i, x in enumerate(self.file) if x["id"] == self.morceau["id"]), -1)
                self.bib.supprimer(id_)
                self._recharger()
                self.enteteChange.emit()
                return QTimer.singleShot(20000, self._soigner)
        nom = sources.nom_fichier
        final = self.racine / nom(fiche["artiste"].split(",")[0]) / (nom(fiche["titre"]) + vieux.suffix)
        n, base = 2, final.stem
        while final.exists() and final != vieux:
            final = final.with_name(f"{base} ({n}){vieux.suffix}")
            n += 1
        final.parent.mkdir(exist_ok=True)
        os.replace(pret, final)
        for ext in (".lrc", ".txt"):
            if vieux.with_suffix(ext).exists() and final != vieux:
                os.replace(vieux.with_suffix(ext), final.with_suffix(ext))
        if final != vieux:
            vieux.unlink()
            if not any(vieux.parent.iterdir()):
                vieux.parent.rmdir()
        pochette = m["pochette"]
        if image:
            pochette = f".hibiki/pochettes/{fiche['cle'].replace(':', '_')}-{id_}.jpg"
            shutil.move(image, self.racine / pochette)
        shutil.rmtree(pret.parent, ignore_errors=True)
        cle = m["cle"]
        if fiche["cle"] not in self.bib.cles():
            cle = fiche["cle"]
            self.annuler(cle)  # il n'est plus à télécharger
        neuf = {"id": id_, "cle": cle, "titre": fiche["titre"], "artiste": fiche["artiste"], "album": fiche["album"],
                "fichier": str(final.relative_to(self.racine)), "pochette": pochette}
        self.bib.renommer(m["cle"], neuf)
        self.file = [self._habiller({**x, **neuf}) if x["id"] == id_ else x for x in self.file]
        if self.morceau and self.morceau["id"] == id_:
            self.morceau = self._habiller({**self.morceau, **neuf})
            self._lire_paroles()
            self.morceauChange.emit()
            self.mpris.change("Metadata")
        self._recharger()
        self.enteteChange.emit()
        self.playlistsChange.emit()
        self.message.emit(f"« {m['titre']} » reconnu : {fiche['titre']}, {fiche['artiste']}")
        QTimer.singleShot(20000, self._soigner)

    def _ecrire_paroles(self, m, texte, genre):
        f = self.racine / m["fichier"]
        if f.exists():
            f.with_suffix(genre).write_text(texte)
        self._parolesRecues.emit(m["cle"], "")

    def _paroles_recues(self, cle, avis):
        self._cherche_paroles = False
        if self.morceau and self.morceau["cle"] == cle:
            self._lire_paroles()
            self._position(self.lecteur.position())
        self.parolesChange.emit()
        if avis:
            self.message.emit(avis)

    def _lire_paroles(self):
        self._paroles, self._ligne = [], -1
        if self.morceau:
            f = self.racine / self.morceau["fichier"]
            for ext, lire in ((".lrc", sources.lire_lrc), (".txt", sources.lire_texte)):
                if not self._paroles and f.with_suffix(ext).exists():
                    self._paroles = lire(f.with_suffix(ext).read_text(errors="replace"))
        self.parolesChange.emit()

    @pyqtSlot()
    def chercherParoles(self):
        m = self.morceau
        if not m or self._cherche_paroles:
            return
        self._cherche_paroles = True
        self.parolesChange.emit()

        def travail():
            try:
                texte, genre = sources.toutes_paroles(m["artiste"], m["titre"], m["duree"], 1, self.racine / m["fichier"])
            except sources.Occupe:
                return self._parolesRecues.emit(m["cle"], "Le site de paroles est occupé. Réessaie dans une minute.")
            if texte:
                return self._ecrire_paroles(m, texte, genre)
            self._parolesRecues.emit(m["cle"], "Personne n'a encore publié ces paroles.")
        threading.Thread(target=travail, daemon=True).start()

    @pyqtSlot()
    def voirParoles(self):
        """Ouvre la recherche de la chanson sur un site de paroles : Uta-Net pour le japonais, Genius sinon."""
        from PyQt6.QtGui import QDesktopServices
        m = self.morceau
        if m:
            QDesktopServices.openUrl(QUrl(sources.page_paroles(m["artiste"], m["titre"], m["album"])))
            self.message.emit("Copie les paroles sur la page, puis clique sur « Coller ».")

    @pyqtSlot()
    def collerParoles(self):
        """Prend le texte copié par l'utilisateur, avec ou sans minutage."""
        texte = QGuiApplication.clipboard().text().strip()
        if not self.morceau or len(texte.splitlines()) < 2:
            return self.message.emit("Copie d'abord les paroles, puis reviens cliquer ici.")
        self._ecrire_paroles(self.morceau, texte, ".lrc" if sources.lire_lrc(texte) else ".txt")

    def _position(self, ms):
        self.compteur.position(ms, self.joue)
        self._ligne = next((i for i in range(len(self._paroles) - 1, -1, -1)
                            if 0 <= self._paroles[i]["t"] <= ms + 150), -1)
        self.positionChange.emit()

    # ----- écoutes -----
    def _compte(self, cle):
        n = self._biblio.rang("cle", cle)
        if n >= 0:
            self._biblio.modifier(n, ecoutes=self._biblio.l[n].get("ecoutes", 0) + 1)
        self.ecoutesChange.emit()

    @pyqtSlot(int, result="QVariantMap")
    def ecoutes(self, jours):
        """Le palmarès : total, temps, chansons et artistes les plus écoutés."""
        l = [self._habiller(m) for m in self.bib.palmares(jours)]
        artistes = {}
        for m in l:
            a = artistes.setdefault(m["artiste"].split(",")[0].split(" & ")[0], {"nom": m["artiste"].split(",")[0].split(" & ")[0], "n": 0, "image": m["image"]})
            a["n"] += m["ecoutes"]
        minutes, total = sum(m["secondes"] for m in l) // 60, sum(m["ecoutes"] for m in l)
        temps = f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{minutes} min"
        return {"total": total, "texte": f"{total} écoute{'s' if total > 1 else ''}  ·  {temps}" if total else "",
                "chansons": l[:100], "artistes": sorted(artistes.values(), key=lambda a: -a["n"])[:5]}

    @pyqtSlot(int, int)
    def jouerEcoutes(self, id_, jours):
        """Lance un morceau du palmarès ; le palmarès devient la file."""
        l = [self._habiller(m) for m in self.bib.palmares(jours)][:100]
        n = next((i for i, m in enumerate(l) if m["id"] == id_), -1)
        if n >= 0:
            self._lancer(l, n)

    def _statut(self, s):
        if s == QMediaPlayer.MediaStatus.EndOfMedia:
            # Hors du rappel du lecteur, sinon changer de source ici peut le bloquer.
            QTimer.singleShot(0, self._charger if self._rep == 2 else self.suivant)

    # ----- reprise après une mise à jour -----
    def session(self):
        return {"vue": self._vue, "file": [m["id"] for m in self.file], "ordre": self.ordre, "rang": self.pos_file,
                "ms": self.lecteur.position(), "joue": self.joue, "alea": self._alea, "rep": self._rep,
                "resultats": self._resultats.l, "titre": self._titre_res, "note": self._note,
                "ecoute": self.compteur.session()}

    def restaurer(self, s):
        self._alea, self._rep = s["alea"], s["rep"]
        self.modeChange.emit()
        self._titre_res, self._note = s["titre"], s["note"]
        self._resultats.remplacer(s["resultats"])
        self._marquer()
        self.rechercheChange.emit()
        self.voir(s["vue"])
        tous = {m["id"]: m for m in self.bib.morceaux()}
        if not 0 <= s["rang"] < len(s["file"]) or s["file"][s["rang"]] not in tous:
            return
        ici = s["file"][s["rang"]]
        self.file = [self._habiller(tous[i]) for i in s["file"] if i in tous]
        self.ordre = [i for i in s["ordre"] if i in tous]
        self.pos_file = next(i for i, m in enumerate(self.file) if m["id"] == ici)

        def placer(etat):
            if etat in (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia):
                self.lecteur.mediaStatusChanged.disconnect(placer)
                self.lecteur.setPosition(s["ms"])
                if s["joue"]:
                    self.lecteur.play()
        self.lecteur.mediaStatusChanged.connect(placer)
        self.lecteur.setSource(QUrl(self.file[self.pos_file]["uri"]))
        self._poser(self.file[self.pos_file])
        e = s.get("ecoute") or {}
        self.compteur.nouveau(self.morceau, e.get("ms", 0), e.get("ligne"))

    def fermer(self):
        self._arret.set()
        if self._recherche_pc:
            self._recherche_pc.arret.set()
        self.compteur.solder()
        for j in self.jobs.values():
            j.annuler()
        self.lecteur.stop()
        self.garde.fermer()
        self.discord.fermer()
        self._sauver()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.pool_pc.shutdown(wait=False, cancel_futures=True)


def creer(app, racine):
    QQuickStyle.setStyle("Basic")
    for p in (ICI / "ui/polices").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(p))
    moteur = QQmlApplicationEngine()
    h = Hibiki(racine) if racine else None
    moteur.rootContext().setContextProperty("hibiki", h)
    moteur.load(QUrl.fromLocalFile(str(ICI / "ui" / ("Main.qml" if h else "SansDisque.qml"))))
    if h:
        h.quitter.connect(app.quit)
        app.aboutToQuit.connect(h.fermer)
    return moteur, h


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Hibiki")
    app.setDesktopFileName("hibiki")
    app.setWindowIcon(QIcon(str(ICI / "ui/hibiki.svg")))
    verrou = QLockFile(str(Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "hibiki.lock"))
    verrou.setStaleLockTime(0)
    if not verrou.tryLock(100):
        from gi.repository import Gio
        Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(NOM, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2",
                                                        "Raise", None, None, 0, 2000)
        return 0
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    moteur, h = creer(app, dossier_musique())
    if not moteur.rootObjects():
        return 1
    if h:
        miseajour.reprendre(moteur, h)
        app.maj = miseajour.MiseAJour(moteur, h, verrou)
    code = app.exec()
    # Un téléchargement interrompu peut encore attendre le réseau : on ne l'attend pas.
    os._exit(code)


if __name__ == "__main__":
    sys.exit(main())
