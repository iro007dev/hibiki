"""Recherche, téléchargement et étiquetage. Aucun code d'interface ici."""
import difflib, json, os, re, shutil, subprocess, time, unicodedata
import urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path

UA = "Mozilla/5.0 (X11; Linux x86_64) Hibiki/1.0"
YTDLP = ["yt-dlp", "--ignore-config", "--no-warnings", "--socket-timeout", "20"]


class Erreur(Exception):
    """Erreur dont le message est montré tel quel."""


class Annule(Exception):
    pass


def http(url, essais=2, limite=8_000_000):
    for n in range(essais):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(r, timeout=15) as f:
                return f.read(limite)
        except urllib.error.HTTPError as e:
            if e.code < 500 or n == essais - 1:
                raise
        except OSError:
            if n == essais - 1:
                raise


# ---------- textes ----------

def normal(s):
    s = unicodedata.normalize("NFKD", s or "").casefold()
    return "".join(c for c in s if c.isalnum())


BRUIT = re.compile(
    r"official|officiel|lyric|parole|\bclip\b|music video|\bm/?v\b|visuali[sz]er|\baudio\b"
    r"|\bhd\b|\b4k\b|\bhq\b|video|vidéo|remaster|full version|color coded|explicit", re.I)


def nettoyer(titre, chaine=""):
    """« ARTISTE - Titre (Official Video) » -> (artiste, titre)"""
    t = re.sub(r"[\(\[【（][^\)\]】）]*[\)\]】）]",
               lambda m: "" if BRUIT.search(m[0]) else m[0], titre)
    chaine = re.sub(r"\s*(- topic|vevo|official.*|officiel.*)$", "", chaine or "", flags=re.I).strip()
    m = re.match(r"\s*(.*?)\s*[『「](.+?)[』」]", t)
    if m and m[1]:
        return m[1].strip(" -–|"), m[2].strip()
    m = re.match(r"\s*(.+?)\s+[-–—]\s+(.+)", t)
    if m:
        artiste, t = m[1], m[2]
    else:
        artiste = chaine
    t = re.split(r"\s+[|｜]\s+", t)[0]
    t = re.sub(r"\s+(official\s+)?(music\s+video|lyrics?( video)?|audio|m/?v)\s*$", "", t, flags=re.I)
    return artiste.strip(' "'), re.sub(r"\s{2,}", " ", t).strip(' "-–') or titre


def nom_fichier(s):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    while len(s.encode()) > 120:
        s = s[:-1]
    return s.strip(" .") or "Sans titre"


# ---------- recherche ----------

def _message(err):
    e = err.lower()
    if any(x in e for x in ("resolve", "unreachable", "timed out", "connection", "network")):
        return "Pas de connexion internet (ou trop lente). Réessaie quand le réseau revient."
    if "impersonat" in e or "client challenge" in e:
        return "Ce site bloque les téléchargements automatiques. Cherche le titre sur YouTube ou SoundCloud."
    if "private" in e:
        return "Ce contenu est privé."
    if "sign in" in e or "bot" in e:
        return "YouTube demande une vérification. Réessaie dans quelques minutes."
    if "unavailable" in e or "not available" in e:
        return "Ce morceau n'est pas disponible depuis ici."
    if "drm" in e:
        return "Ce morceau est protégé, il ne peut pas être téléchargé."
    if "unsupported url" in e:
        return "Je ne reconnais pas ce lien."
    ligne = [x for x in err.strip().splitlines() if x.strip()]
    return re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", ligne[-1])[:200] if ligne else "Échec du téléchargement."


def _ytdlp_json(args, delai=90):
    try:
        p = subprocess.run([*YTDLP, *args], capture_output=True, text=True, timeout=delai)
    except subprocess.TimeoutExpired:
        raise Erreur("C'est trop long, la connexion est peut-être mauvaise. Réessaie.")
    lignes = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
    if not lignes and p.returncode:
        raise Erreur(_message(p.stderr))
    return lignes


def _vignette(e):
    if (e.get("extractor_key") or e.get("ie_key") or "").lower().startswith("youtube"):
        return f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg"
    v = e.get("thumbnail") or next((t["url"] for t in reversed(e.get("thumbnails") or []) if t.get("url")), "")
    return v or ""


def _site(e):
    k = (e.get("extractor_key") or e.get("ie_key") or "").lower()
    return next((s for s in ("youtube", "soundcloud", "bandcamp") if k.startswith(s)), k or "web")


def _piste(e):
    chaine = e.get("channel") or e.get("uploader") or ""
    artiste, titre = nettoyer(e.get("title") or e.get("url") or "", chaine)
    site = _site(e)
    return {"cle": f"{site}:{e['id']}", "titre": e.get("track") or titre,
            "artiste": e.get("artist") or artiste, "album": e.get("album") or "",
            "brut": e.get("title") or "", "chaine": chaine, "duree": int(e.get("duration") or 0),
            "vignette": _vignette(e), "url": e.get("webpage_url") or e.get("url"), "site": site}


def chercher(texte, source="youtube"):
    """Renvoie {"titre": nom de playlist ou "", "pistes": [...], "note": ""}"""
    texte = texte.strip()
    if re.match(r"(www\.|open\.spotify|music\.youtube|youtu\.?be|soundcloud\.com)", texte):
        texte = "https://" + texte
    if texte.startswith("spotify:"):
        texte = "https://open.spotify.com/" + "/".join(texte.split(":")[1:3])
    if re.match(r"https?://", texte):
        hote = urllib.parse.urlparse(texte).hostname or ""
        if hote.endswith("spotify.com") or hote == "spotify.link":
            return spotify(texte)
        if hote.endswith("archive.org"):
            m = re.search(r"/(?:details|download|embed)/([^/?#]+)", texte)
            if not m:
                raise Erreur("Colle le lien d'un album d'Internet Archive.")
            pistes = album_archive(m[1])
            return {"titre": pistes[0]["album"] if len(pistes) > 1 else "", "pistes": pistes, "note": ""}
        # « watch?v=…&list=RD… » est un mix infini : on ne prend que le morceau.
        liste = urllib.parse.parse_qs(urllib.parse.urlparse(texte).query).get("list", [""])[0]
        opt = ["--no-playlist"] if "v=" in texte and liste.startswith("RD") else ["--yes-playlist"]
        es = _ytdlp_json(["--flat-playlist", "-I", "1:500", "-j", *opt, "--", texte], 180)
        es = [e for e in es if e.get("id") and e.get("title") not in ("[Deleted video]", "[Private video]")]
        nom = (es[0].get("playlist_title") or es[0].get("playlist") or "") if es else ""
        note = "Seuls les 500 premiers titres sont pris." if len(es) >= 500 else ""
        return {"titre": nom if len(es) > 1 else "", "pistes": [_piste(e) for e in es], "note": note}
    if source == "archive":
        return archive(texte)
    prefixe = {"youtube": "ytsearch20:", "soundcloud": "scsearch20:"}[source]
    es = _ytdlp_json(["--flat-playlist", "-j", "--", prefixe + texte])
    es = [e for e in es if e.get("id") and e.get("duration")]
    return {"titre": "", "pistes": [_piste(e) for e in es], "note": ""}


def _secondes(v):
    """« 341.65 » ou « 5:41 »"""
    try:
        s = 0.0
        for x in str(v or 0).split(":"):
            s = s * 60 + float(x)
        return round(s)
    except ValueError:
        return 0


def album_archive(id_):
    """Les morceaux MP3 d'un album d'Internet Archive."""
    try:
        d = json.loads(http("https://archive.org/metadata/" + urllib.parse.quote(id_)))
    except (OSError, ValueError):
        raise Erreur("Internet Archive ne répond pas. Réessaie dans un moment.")

    def un(v):
        v = (v[0] if v else "") if isinstance(v, list) else v or ""
        try:
            # Certaines étiquettes ont été mal encodées : « RenÃ© » pour « René ».
            return v.encode("cp1252").decode("utf-8")
        except UnicodeError:
            return v

    infos, vus, pistes = d.get("metadata") or {}, set(), []
    for f in d.get("files") or []:
        nom = f["name"]
        # Le même morceau existe souvent en plusieurs qualités : on garde le premier.
        base = re.sub(r"_(64kb|128kb|vbr)$", "", nom.rsplit(".", 1)[0])
        if not nom.lower().endswith(".mp3") or base in vus:
            continue
        vus.add(base)
        titre = un(f.get("title")) or base.rsplit("/", 1)[-1].replace("_", " ")
        artiste = un(f.get("artist")) or un(f.get("creator")) or un(infos.get("creator")) or "Artiste inconnu"
        pistes.append({"cle": f"archive:{id_}/{nom}", "titre": titre, "artiste": artiste,
                       "album": un(f.get("album")) or un(infos.get("title")), "brut": titre, "chaine": artiste,
                       "duree": _secondes(f.get("length")), "vignette": "https://archive.org/services/img/" + id_,
                       "url": f"https://archive.org/download/{id_}/{urllib.parse.quote(nom)}", "site": "archive"})
    if not pistes:
        raise Erreur("Pas de musique à télécharger sur cette page d'Internet Archive.")
    return pistes


def archive(texte):
    """Cherche dans les labels en ligne d'Internet Archive, dont la musique est libre."""
    mots = " ".join(re.findall(r"\w+", texte))
    if not mots:
        return {"titre": "", "pistes": [], "note": ""}
    q = urllib.parse.urlencode({"q": f"({mots}) AND mediatype:audio AND collection:netlabels", "fl[]": "identifier",
                                "rows": 8, "output": "json"})
    try:
        ids = [x["identifier"] for x in json.loads(http("https://archive.org/advancedsearch.php?" + q))["response"]["docs"]]
    except (OSError, ValueError, KeyError):
        raise Erreur("Internet Archive ne répond pas. Réessaie dans un moment.")

    def album(i):
        try:
            return album_archive(i)[:15]
        except Erreur:
            return []
    with ThreadPoolExecutor(4) as e:
        pistes = [p for l in e.map(album, ids) for p in l]
    return {"titre": "", "pistes": pistes, "note": "Musique libre, publiée par de petits labels." if pistes else ""}


def lire_spotify(html):
    m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    try:
        ent = json.loads(m[1])["props"]["pageProps"]["state"]["data"]["entity"]
    except (TypeError, KeyError, ValueError):
        raise Erreur("Spotify n'a pas donné la liste. La playlist est peut-être privée.")
    images = (ent.get("visualIdentity") or {}).get("image") or []
    image = images[0].get("url", "") if images else ""
    brutes = ent.get("trackList") or []
    seul = ent.get("type") == "track"
    if seul:
        brutes = [{"uri": ent["uri"], "title": ent["name"], "duration": ent.get("duration", 0),
                   "subtitle": ", ".join(a["name"] for a in ent.get("artists", []))}]
    pistes = [{"cle": "spotify:" + t["uri"].split(":")[-1], "titre": t["title"],
               "artiste": (t.get("subtitle") or "").replace("\u00a0", " "), "album": "",
               "brut": t["title"], "chaine": "", "duree": round((t.get("duration") or 0) / 1000),
               "vignette": image, "url": "", "site": "spotify"} for t in brutes if t.get("title")]
    note = "Spotify ne montre que les 100 premiers titres d'une playlist." if len(pistes) >= 100 else ""
    return {"titre": "" if seul else ent.get("name", "Playlist Spotify"), "pistes": pistes, "note": note}


def spotify(url):
    m = re.search(r"/(playlist|album|track)/([A-Za-z0-9]+)", url)
    if not m:
        raise Erreur("Colle un lien de playlist, d'album ou de titre Spotify.")
    try:
        html = http(f"https://open.spotify.com/embed/{m[1]}/{m[2]}").decode("utf-8", "replace")
    except urllib.error.HTTPError:
        raise Erreur("Spotify ne trouve pas ce lien. La playlist est peut-être privée.")
    except OSError:
        raise Erreur(_message("network"))
    return lire_spotify(html)


VARIANTES = ("live", "cover", "nightcore", "remix", "karaoke", "instrumental", "sped up", "slowed",
             "reverb", "8d", "reaction", "tutorial", "acoustic", "1 hour", "piano", "en concert")


def sans_parentheses(t):
    return re.sub(r"\s*[\(\[（【].*?[\)\]）】]", "", t).strip() or t


def choisir(piste, candidats):
    """Meilleure vidéo pour un titre connu, ou None si rien de crédible.
    Le titre doit être présent et la durée proche : mieux vaut rien qu'une autre chanson."""
    titre, voulu = normal(sans_parentheses(piste["titre"])), piste["titre"].casefold()
    artiste = normal(re.split(r",|&| feat", piste["artiste"])[0])

    def note(c):
        ecart = abs(c["duree"] - piste["duree"]) if piste["duree"] else 0
        brut = c["brut"].casefold()
        if titre not in normal(brut) or ecart > 12:
            return -999
        n = 40 - ecart * 2
        n += 25 if artiste and artiste in normal(brut + c["chaine"]) else 0
        n += 15 if titre == normal(sans_parentheses(nettoyer(c["brut"], c["chaine"])[1])) else 0
        n += 8 if c["chaine"].endswith("- Topic") else 0
        n -= 35 * sum(1 for v in VARIANTES
                      if re.search(rf"\b{v}\b", brut) and not re.search(rf"\b{v}\b", voulu))
        n -= 35 * sum(1 for v in ("歌ってみた", "カラオケ", "弾いてみた", "叩いてみた") if v in brut)
        return n
    m = max(candidats, key=note, default=None)
    return m if m and note(m) >= 40 else None


# ---------- infos et paroles ----------

EN_CONCERT = re.compile(r"\blive\b|ライブ", re.I)


def infos_deezer(artiste, titre, duree):
    """Album, pochette et noms propres, seulement si la correspondance est sûre."""
    simple = re.sub(r"\s*[\(\[].*?[\)\]]", "", titre).strip() or titre
    q = urllib.parse.quote(f"{re.split(r',|&', artiste)[0]} {simple}")
    try:
        data = json.loads(http(f"https://api.deezer.com/search?limit=10&q={q}")).get("data", [])
    except (OSError, ValueError):
        return None
    for d in data:
        a, b = normal(d["artist"]["name"]), normal(artiste)
        memes_noms = a and b and (a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() > .8)
        t1, t2 = normal(d["title_short"]), normal(titre)
        memes_titres = t1 and t2 and (t1 in t2 or t2 in t1)
        # Un clip studio ne doit pas prendre le nom de la version concert.
        if EN_CONCERT.search(f"{d['title']} {d['album']['title']}") and not EN_CONCERT.search(titre):
            continue
        if memes_noms and memes_titres and abs(d["duration"] - duree) <= 12:
            return {"artiste": d["artist"]["name"], "titre": d["title"],
                    "album": d["album"]["title"], "pochette": d["album"].get("cover_xl") or ""}
    return None


class Occupe(Exception):
    """Le site de paroles ne répond pas ou demande d'attendre."""


# Noms sous lesquels un même artiste est rangé
ALIAS = [{"ヨルシカ", "Yorushika"}, {"とた", "Tota"}, {"ざらめ", "Zarame"}]


def choisir_paroles(artiste, titre, duree, trouvees):
    """(texte, ".lrc") si le minutage convient au fichier, sinon (texte, ".txt"), sinon ("", "")."""
    noms = {normal(artiste)} | {normal(n) for g in ALIAS if normal(artiste) in {normal(x) for x in g} for n in g}

    def bon(r):
        qui = r.get("artistName") or ""
        a, t = {normal(qui), *(normal(x) for x in re.split(r"[,&/×、()]| feat\.? | x ", qui))}, r.get("trackName") or ""
        titres = {normal(t), normal(sans_parentheses(t)), *(normal(x) for x in t.split(" - "))}
        return bool((noms - {""}) & a) and normal(titre) in titres
    # Un clip plus long que l'album décalerait les paroles : on ne garde alors que le texte.
    l = sorted((r for r in trouvees if bon(r) and abs(r["duration"] - duree) <= 45), key=lambda r: abs(r["duration"] - duree))
    for r in l:
        if r.get("syncedLyrics") and abs(r["duration"] - duree) <= 3:
            return r["syncedLyrics"], ".lrc"
    for r in l:
        texte = r.get("plainLyrics") or re.sub(r"\[[^\]]*\] ?", "", r.get("syncedLyrics") or "")
        if texte.strip():
            return texte.strip(), ".txt"
    return "", ""


def paroles(artiste, titre, duree, pause=0):
    """Cherche sur LRCLIB. Lève Occupe s'il faut réessayer plus tard."""
    simple = re.sub(r"\s*[\(\[（].*?[\)\]）]", "", titre).split(" - ")[0].strip() or titre
    artiste = re.split(r",|&", artiste)[0].strip()
    autres = [n for g in ALIAS if artiste in g for n in g if n != artiste]
    demandes = [{"track_name": simple, "artist_name": artiste}, *({"q": f"{n} {simple}"} for n in autres)]
    trouvees = []
    for k, d in enumerate(demandes):
        if k:
            time.sleep(pause)
        try:
            trouvees += json.loads(http("https://lrclib.net/api/search?" + urllib.parse.urlencode(d)))
        except (OSError, ValueError):
            raise Occupe
        texte, genre = choisir_paroles(artiste, simple, duree, trouvees)
        if genre == ".lrc":
            break
    return texte, genre


def paroles_fichier(chemin):
    """Paroles déjà rangées dans le fichier audio, ou dans un .lrc / .txt posé à côté."""
    for ext in (".lrc", ".txt"):
        try:
            texte = Path(chemin).with_suffix(ext).read_text(errors="replace").strip()
        except OSError:
            continue
        if texte:
            return texte, ".lrc" if lire_lrc(texte) else ".txt"
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json",
                        "file:" + str(chemin)], capture_output=True, text=True, errors="replace")
    try:
        d = json.loads(p.stdout)
    except ValueError:
        return "", ""
    for x in (d.get("format", {}), *d.get("streams", [])):
        for k, v in x.get("tags", {}).items():
            if re.match(r"(unsynced|synced)?lyrics", k, re.I) and v.strip():
                return v.strip(), ".lrc" if lire_lrc(v) else ".txt"
    return "", ""


def noms_artiste(artiste):
    a = re.split(r",|&", artiste)[0].strip()
    return {normal(a)} | {normal(n) for g in ALIAS if normal(a) in {normal(x) for x in g} for n in g}


def videos_officielles(artiste, titre, duree, trouvees):
    """Les vidéos de la chanson mises en ligne par l'artiste lui-même, durée la plus proche d'abord."""
    noms, bonnes = noms_artiste(artiste) - {""}, []
    for v in trouvees:
        chaine = re.sub(r"(?i)\s*(official|officiel|channel|公式|オフィシャル|チャンネル)\s*", " ", v.get("channel") or "")
        nom = v.get("title") or ""
        # Le titre doit être un morceau entier du nom : « Lily / Anna », jamais « Lilypad ».
        bouts = {normal(b) for b in re.split(r"[/／|\-–—「」『』【】\[\]()（）\"]", nom)}
        autre = any(re.search(rf"\b{re.escape(x)}\b", nom, re.I) and not re.search(rf"\b{re.escape(x)}\b", titre, re.I)
                    for x in VARIANTES)
        if normal(chaine) in noms and normal(titre) in bouts and not autre and abs((v.get("duration") or 0) - duree) <= 60:
            bonnes.append(v)
    return sorted(bonnes, key=lambda v: abs(v["duration"] - duree))


def paroles_description(texte):
    """Le bloc sous « [Lyrics] » ou « 歌詞 » dans la description d'une vidéo, sans les crédits du début."""
    lignes = [l.strip() for l in texte.splitlines()]
    debut = next((i for i, l in enumerate(lignes)
                  if re.fullmatch(r"[\[【■▼◾＜<\s\-―ー]*(lyrics?|歌詞|paroles)[\]】＞>\s\-―ー:：]*", l, re.I)), None)
    if debut is None:
        return ""
    bloc = []
    for l in lignes[debut + 1:]:
        if re.match(r"[\[【■▼◾]|https?://|#\S|[-―ー=_・*]{4,}$", l):
            break
        bloc.append(l)
    credits = [i for i, l in enumerate(bloc[:14]) if re.search(r"[:：]|作詞|作曲|編曲", l)]
    bloc = bloc[credits[-1] + 1:] if credits else bloc
    return "\n".join(bloc).strip() if sum(map(bool, bloc)) >= 6 else ""


def lire_vtt(texte):
    """Sous-titres WebVTT en paroles minutées (.lrc)."""
    sortie, avant = [], ""
    for bloc in re.split(r"\n\s*\n", texte.replace("\r", "")):
        m = re.search(r"(?m)^(?:(\d+):)?(\d+):(\d+\.\d+) -->.*\n([\s\S]*)", bloc)
        if not m:
            continue
        mots = unescape(re.sub(r"<[^>]*>", "", m[4]))
        mots = " ".join(re.sub(r"[\u200b\ufeff♪♫]", "", mots).split())
        if mots and mots != avant:
            sortie.append(f"[{int(m[1] or 0) * 60 + int(m[2]):02d}:{float(m[3]):05.2f}]{mots}")
            avant = mots
    return "\n".join(sortie) if len(sortie) >= 6 else ""


def paroles_artiste(artiste, titre, duree):
    """Ce que l'artiste publie sur sa propre chaîne : sous-titres écrits à la main, sinon description."""
    simple, qui = sans_parentheses(titre).split(" - ")[0].strip(), re.split(r",|&", artiste)[0].strip()
    try:
        liste = videos_officielles(qui, simple, duree, _ytdlp_json(["--flat-playlist", "-j", "--", f"ytsearch10:{qui} {simple}"], 45))
        reserve = ""
        for v in liste[:2]:
            j = (_ytdlp_json(["--skip-download", "-j", "--", f"https://www.youtube.com/watch?v={v['id']}"], 60) or [{}])[0]
            st = {k: x for k, x in (j.get("subtitles") or {}).items() if k != "live_chat"}
            japonais = re.search(r"[\u3040-\u30ff\u3400-\u9fff]", simple + qui)
            langue = next((k for l in ([j.get("language")] if j.get("language") else []) + (["ja"] if japonais else ["fr", "en"])
                           for k in st if k.split("-")[0] == l.split("-")[0]), None)
            url = next((x["url"] for x in st.get(langue, []) if x["ext"] == "vtt"), None)
            lrc = lire_vtt(http(url).decode("utf-8", "replace")) if url else ""
            if lrc and abs((j.get("duration") or 0) - duree) <= 2:
                return lrc, ".lrc"
            reserve = reserve or paroles_description(j.get("description") or "") or re.sub(r"(?m)^\[[^\]]*\]", "", lrc)
    except OSError:
        raise Occupe
    except Erreur as e:
        if re.search("vérification|connexion", str(e)):
            raise Occupe
        return "", ""
    return (reserve, ".txt") if reserve else ("", "")


def toutes_paroles(artiste, titre, duree, pause=0, fichier=None):
    """Essaie chaque source dans l'ordre : le fichier lui-même, LRCLIB, puis la chaîne de l'artiste."""
    texte, genre = paroles_fichier(fichier) if fichier else ("", "")
    if texte:
        return texte, genre
    occupe = False
    for source in (lambda: paroles(artiste, titre, duree, pause), lambda: paroles_artiste(artiste, titre, duree)):
        try:
            texte, genre = source()
        except Occupe:
            occupe = True
            continue
        if texte:
            return texte, genre
    if occupe:
        raise Occupe
    return "", ""


def page_paroles(artiste, titre, album=""):
    titre, artiste = sans_parentheses(titre).split(" - ")[0], re.split(r",|&", artiste)[0].strip()
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", titre + artiste + (album or "")):
        return "https://www.uta-net.com/search/?" + urllib.parse.urlencode({"Keyword": titre, "Aselect": 2, "Bselect": 3})
    return "https://genius.com/search?" + urllib.parse.urlencode({"q": f"{artiste} {titre}"})


def lire_texte(texte):
    """Paroles sans minutage."""
    return [{"t": -1, "mots": l.strip()} for l in texte.strip().splitlines()]


def lire_lrc(texte):
    lignes = []
    for l in texte.splitlines():
        temps = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", l)
        mots = re.sub(r"\[[^\]]*\]", "", l).strip()
        lignes += [{"t": int((int(m) * 60 + float(s)) * 1000), "mots": mots} for m, s in temps]
    return sorted(lignes, key=lambda x: x["t"])


# ---------- téléchargement ----------

def _lancer(cmd, job, ligne=None):
    """Lance un programme que job.annuler() peut arrêter."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    job.processus = p
    try:
        for l in p.stdout:
            if ligne:
                ligne(l)
        err = p.stderr.read()
        p.wait()
    finally:
        job.processus = None
    if job.annule:
        raise Annule
    if p.returncode:
        raise Erreur(_message(err))


def _codec(fichier):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "stream=codec_name:format=duration", "-of", "json", str(fichier)],
                       capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        return d["streams"][0]["codec_name"], float(d["format"].get("duration") or 0)
    except (ValueError, KeyError, IndexError):
        raise Erreur("Le fichier reçu est abîmé. Réessaie.")


def lire_fichier(chemin):
    """Étiquettes et durée d'un fichier audio du disque."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,codec_tag_string:format=duration:format_tags:stream_tags",
                        "-of", "json", "file:" + str(chemin)], capture_output=True, text=True, errors="replace")
    try:
        d = json.loads(r.stdout)
        son = next(x for x in d["streams"] if x["codec_type"] == "audio")
        duree = float(d["format"]["duration"])
    except (ValueError, KeyError, StopIteration):
        raise Erreur("Ce n'est pas un fichier de musique lisible.")
    if son.get("codec_tag_string") == "drms" or Path(chemin).suffix.lower() == ".m4p":
        raise Erreur("Ce fichier est protégé, il ne peut pas être importé.")
    t = {k.lower(): v for x in (son, d["format"]) for k, v in x.get("tags", {}).items()}
    return {"titre": t.get("title") or Path(chemin).stem, "artiste": t.get("artist") or "Artiste inconnu",
            "album": t.get("album", ""), "duree": round(duree)}


def meme_morceau(fiche, pistes):
    """La piste en attente qui correspond au fichier : même titre, même artiste, durée proche."""
    def net(s):
        return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold())
    def artiste(a, b):
        return net(a) == net(b) or {net(a), net(b)} == {"ヨルシカ", "yorushika"}
    return next((p for p in pistes if net(fiche["titre"]) == net(p["titre"]) and artiste(fiche["artiste"], p["artiste"])
                 and abs(fiche["duree"] - (p["duree"] or 0)) <= 4), None)


def _recevoir(url, tmp, job, ligne):
    """Récupère le son avec yt-dlp et renvoie le fichier obtenu."""
    _lancer([*YTDLP, "-f", "ba[ext=m4a]/ba[ext=mp3]/b[ext=mp3]/ba/b", "--no-playlist", "--newline", "--progress",
             "--quiet", "--retries", "10", "--fragment-retries", "10",
             "--progress-template", "download:HBK %(progress._percent_str)s",
             "-o", str(tmp / "audio.%(ext)s"), "--write-info-json", "--", url], job, ligne)
    source = next((f for f in tmp.glob("audio.*")
                   if not f.name.endswith((".json", ".part", ".ytdl", ".jpg"))), None)
    if not source:
        raise Erreur("Rien n'a été téléchargé. Réessaie.")
    return source


def telecharger(piste, racine, job, progres):
    """Télécharge, range et étiquette. Renvoie la fiche pour la bibliothèque.
    progres(etat, fraction)"""
    racine = Path(racine)
    if shutil.disk_usage(racine).free < 500_000_000:
        raise Erreur("Il reste moins de 500 Mo sur le disque.")
    id_ = re.sub(r"[^A-Za-z0-9_-]", "_", piste["cle"])
    tmp = racine / ".hibiki" / "en-cours" / id_
    tmp.mkdir(parents=True, exist_ok=True)

    url, certain = piste["url"], piste["site"] in ("spotify", "fichier", "archive")
    if certain and not url:
        progres("recherche", 0)
        c = choisir(piste, chercher(f"{piste['artiste']} {piste['titre']}")["pistes"])
        if job.annule:
            raise Annule
        if not c:
            raise Erreur("Pas trouvé d'enregistrement fidèle sur YouTube.")
        url = c["url"]
        piste = {**piste, "vignette": piste["vignette"] or c["vignette"]}

    progres("telecharge", 0)

    def ligne(l):
        m = re.match(r"HBK\s+([\d.]+)%", l)
        if m:
            progres("telecharge", float(m[1]) / 100)

    local = piste["site"] == "fichier"
    if local:
        source = Path(url)
        if not source.is_file():
            raise Erreur("Le fichier à importer n'est plus là.")
    else:
        source = _recevoir(url, tmp, job, ligne)

    progres("finition", 1)
    codec, duree = _codec(source)
    infos = {}
    try:
        infos = {} if local else json.loads((tmp / "audio.info.json").read_text())
    except (OSError, ValueError):
        pass
    artiste, titre, album = piste["artiste"], piste["titre"], piste["album"]
    if not certain:
        artiste = infos.get("artist") or artiste
        titre = infos.get("track") or titre
        album = infos.get("album") or album
    artiste = artiste or infos.get("uploader") or "Artiste inconnu"
    dz = infos_deezer(artiste, titre, duree)
    if dz:
        album = album or dz["album"]
        if not certain:
            artiste, titre = dz["artiste"], dz["titre"]
    if local:
        # La pochette contenue dans le fichier passe avant celles d'internet.
        incluse = tmp / "incluse.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", "file:" + str(source), "-map", "0:v:0",
                        "-frames:v", "1", str(incluse)], capture_output=True)
        if incluse.is_file():
            infos["thumbnail"], dz = incluse.as_uri(), None
    pochette = _pochette([dz and dz["pochette"], infos.get("thumbnail"), piste["vignette"]], tmp, job)

    ext = "mp3" if codec == "mp3" else "m4a"
    son = ["-c:a", "copy"] if codec in ("mp3", "aac") else ["-c:a", "aac", "-b:a", "192k"]
    dossier = racine / nom_fichier(re.split(r",", artiste)[0])
    final = dossier / f"{nom_fichier(titre)}.{ext}"
    n = 2
    while final.exists():
        final = dossier / f"{nom_fichier(titre)} ({n}).{ext}"
        n += 1
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source)]
    if pochette:
        cmd += ["-i", str(pochette), "-map", "0:a:0", "-map", "1:v:0", "-c:v", "copy",
                "-disposition:v:0", "attached_pic"]
    else:
        cmd += ["-map", "0:a:0"]
    cmd += [*son, "-map_metadata", "-1", "-metadata", f"title={titre}", "-metadata", f"artist={artiste}",
            "-metadata", f"album={album}"]
    cmd += ["-id3v2_version", "3"] if ext == "mp3" else ["-movflags", "+faststart"]
    pret = tmp / f"pret.{ext}"
    _lancer([*cmd, str(pret)], job)

    try:
        texte, genre = paroles_fichier(piste["url"]) if piste.get("site") == "fichier" else ("", "")
        if not texte and not local:  # pour un fichier du PC, elles sont cherchées ensuite, en arrière-plan
            texte, genre = paroles(artiste, titre, duree)
    except Occupe:
        texte = ""  # l'appli réessaiera plus tard
    if job.annule:
        raise Annule
    dossier.mkdir(parents=True, exist_ok=True)
    os.replace(pret, final)
    if texte:
        final.with_suffix(genre).write_text(texte)
    img = ""
    if pochette:
        (racine / ".hibiki/pochettes").mkdir(exist_ok=True)
        img = f".hibiki/pochettes/{id_}.jpg"
        shutil.copyfile(pochette, racine / img)
    shutil.rmtree(tmp, ignore_errors=True)
    return {"cle": piste["cle"], "titre": titre, "artiste": artiste, "album": album,
            "duree": round(duree), "fichier": str(final.relative_to(racine)), "pochette": img}


def _pochette(urls, tmp, job):
    for i, u in enumerate(x for x in urls if x):
        try:
            brut = tmp / f"image{i}"
            brut.write_bytes(http(u))
            _lancer(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(brut), "-frames:v", "1", "-vf",
                     "crop='min(iw,ih)':'min(iw,ih)',scale=600:600", "-q:v", "3",
                     str(tmp / "pochette.jpg")], job)
            return tmp / "pochette.jpg"
        except (OSError, Erreur):
            continue
    return None
