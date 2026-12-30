"""Reconnaît une chanson à son empreinte sonore, en la comparant aux extraits officiels d'Apple."""
import difflib, json, re, shutil, subprocess, tempfile, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sources

SEUIL = 0.2     # part de l'empreinte qui diffère : presque 0 pour le même enregistrement, 0,4 ou plus sinon
_catalogues = {}


def _itunes(chemin, **k):
    try:
        r = json.loads(sources.http(f"https://itunes.apple.com/{chemin}?" + urllib.parse.urlencode({"country": "jp", **k})))
    except (OSError, ValueError):
        raise sources.Occupe
    return [x for x in r["results"] if x.get("trackId") and x.get("previewUrl") and x.get("trackTimeMillis")]


def empreinte(fichier):
    r = subprocess.run(["fpcalc", "-raw", "-length", "0", "-json", str(fichier)], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)["fingerprint"]
    except (ValueError, KeyError):
        return []


def ecart(extrait, morceau):
    """Fait glisser l'extrait sur le morceau et renvoie la plus petite différence, de 0 à 1."""
    e = extrait[8:-8:6]
    long = len(extrait) - 16
    if len(e) < 10 or len(morceau) < long:
        return 1
    return min(sum((a ^ b).bit_count() for a, b in zip(e, morceau[i:i + long:6])) for i in range(len(morceau) - long + 1)) / (32 * len(e))


def _catalogue(cles):
    """Toutes les chansons des artistes déjà dans la bibliothèque. cles : un identifiant Apple par artiste."""
    neufs = [c for c in cles if c not in _catalogues]
    if neufs:
        for x in _itunes("lookup", id=",".join(neufs[:100])):
            c = str(x["trackId"])
            if c in neufs:
                _catalogues[c] = _itunes("lookup", id=x["artistId"], entity="song", limit=200)
                time.sleep(1)
    return [x for c in cles for x in _catalogues.get(c, [])]


def trouver(fichier, titre, artiste, duree, cles, large=False):
    """La fiche Apple du morceau, ou None. large : accepte un clip plus long ou plus court que l'album."""
    mienne = empreinte(fichier) if shutil.which("fpcalc") else []
    if not mienne:
        return None
    inconnu = artiste in ("", "Artiste inconnu")
    propre = sources.sans_parentheses(titre)
    essais = _itunes("search", term=propre if inconnu else f"{artiste} {propre}", entity="song", limit=25) + _catalogue(cles)
    marge, vus = 25 if large else 3, {}
    for x in essais:
        x["ecart_duree"] = abs(x["trackTimeMillis"] / 1000 - duree)
        cle = (x["trackName"], x["artistName"], round(x["trackTimeMillis"] / 1000))
        # Le même enregistrement sort souvent en single puis en album : on préfère l'album.
        if x["ecart_duree"] <= marge and (cle not in vus or "- Single" in vus[cle]["collectionName"]):
            vus[cle] = x
    ressemble = lambda x: difflib.SequenceMatcher(None, sources.normal(titre), sources.normal(x["trackName"])).ratio()
    liste = sorted(vus.values(), key=lambda x: (-ressemble(x) if ressemble(x) > .6 else 0, x["ecart_duree"]))[:60]

    with tempfile.TemporaryDirectory() as tmp:
        def note(x):
            f = Path(tmp) / f"{x['trackId']}.m4a"
            try:
                f.write_bytes(sources.http(x["previewUrl"]))
            except OSError:
                return 1, x
            return ecart(empreinte(f), mienne), x
        for i in range(0, len(liste), 4):
            with ThreadPoolExecutor(4) as e:
                n, x = min(e.map(note, liste[i:i + 4]), key=lambda r: r[0])
            if n < SEUIL:
                return {"cle": f"apple:{x['trackId']}", "titre": x["trackName"], "artiste": x["artistName"],
                        "album": re.sub(r" - (Single|EP)$", "", x["collectionName"]),
                        "image": x["artworkUrl100"].replace("100x100bb", "600x600bb")}
    return None


def reecrire(fichier, fiche, dossier):
    """Copie du fichier avec les vraies étiquettes et la vraie pochette. Le son n'est pas touché."""
    dossier.mkdir(parents=True, exist_ok=True)
    image = dossier / "pochette.jpg"
    try:
        image.write_bytes(sources.http(fiche["image"]))
    except OSError:
        image = None
    sortie = dossier / ("pret" + fichier.suffix)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", "file:" + str(fichier)]
    cmd += ["-i", str(image), "-map", "0:a:0", "-map", "1:v:0", "-c:v", "copy", "-disposition:v:0", "attached_pic"] if image else ["-map", "0:a:0"]
    cmd += ["-c:a", "copy", "-map_metadata", "-1"]
    for k, v in (("title", "titre"), ("artist", "artiste"), ("album", "album")):
        cmd += ["-metadata", f"{k}={fiche[v]}"]
    cmd += ["-id3v2_version", "3"] if fichier.suffix == ".mp3" else ["-movflags", "+faststart"]
    if subprocess.run([*cmd, str(sortie)], capture_output=True).returncode:
        raise sources.Erreur("Impossible de réécrire ce fichier.")
    return sortie, image
