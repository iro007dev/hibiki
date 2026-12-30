# Hibiki 響

Lecteur de musique hors ligne pour Linux, avec pochettes, paroles et un style de disque japonais et de manga.
Écrit en Python, PyQt6 et QML.

![Bibliothèque de Hibiki](captures/bibliotheque.png)

| Paroles synchronisées | Mes écoutes |
|---|---|
| ![Paroles et vinyle](captures/paroles.png) | ![Compteur d’écoutes](captures/ecoutes.png) |

<sub>Artistes, titres, paroles et pochettes des captures sont inventés.</sub>

- Recherche, téléchargement et import de fichiers, playlists, compteur d’écoutes.
- Paroles synchronisées, couleurs tirées de l’image de fond.
- Commandes multimédia (MPRIS) et statut Discord.

## Installer

Il faut Python 3, PyQt6 (avec QtMultimedia et Qt Quick), PyGObject, `yt-dlp`, `ffmpeg`
et la police d’icônes Material Symbols Rounded.
Facultatifs : `fpcalc` (Chromaprint) pour reconnaître les morceaux, `python-materialyoucolor` pour les couleurs.

```sh
git clone https://github.com/iro007dev/hibiki.git
cd hibiki
python3 hibiki.py
```

La musique va dans `~/Musique/Hibiki`. Pour un autre dossier, écrire son chemin dans `~/.config/hibiki/dossier`,
ou lancer avec `HIBIKI_DOSSIER=/chemin`. L’appli est faite pour Linux ; l’extinction de l’écran demande Hyprland.

Ne télécharger que ce que l’on a le droit de copier : œuvres libres, avec l’accord de l’artiste, ou selon la loi
de son pays et les conditions du site. Aucune musique n’est fournie ici.

## Fonctionnement

- Rangement : `<Artiste>/<Titre>.m4a`, paroles à côté en `.lrc`,
  playlists dans `Playlists/*.m3u8` (chemins relatifs). Pour un téléphone : copier tout le dossier.
- La base, les pochettes et les images de fond (`fonds/`) sont dans `.hibiki`, dans le dossier de musique.
- Sources : YouTube et SoundCloud (yt-dlp). Pour Spotify, seule la liste des titres est lue
  (100 au maximum) ; chaque titre est ensuite cherché sur YouTube.
- Internet Archive (labels libres, `collection:netlabels`) : recherche et liens. Jamendo : liens seulement. Audiomack ne marche plus avec yt-dlp (2026-12-29).
- Bandcamp bloque les outils automatiques, YT Music n'a pas de catalogue au Congo.
- Import : bouton « Importer » ou glisser-déposer dans « Ma musique » (un titre en attente de même nom reprend sa place dans la playlist).
- Si YouTube ne marche plus : mettre yt-dlp à jour.

`couleurs.py` palette tirée de l'image de fond (python-materialyoucolor, facultatif), `sources.py` recherche et téléchargement, `bibliotheque.py` base SQLite, `mpris.py` lien avec les
widgets, `miseajour.py` applique les modifications du code sans fermer l'appli, `hibiki.py` application, `ui/` interface QML.

Sources de paroles, dans l’ordre (`toutes_paroles`) : étiquettes du fichier ou .lrc/.txt à côté, LRCLIB, chaîne YouTube de l’artiste lui-même (sous-titres, sinon description). Nouvelle source : augmenter `SOURCES_PAROLES`.

Paroles : LRCLIB, à une demande toutes les 3 s (le site bloque au-delà) ; `.lrc` si le minutage convient, sinon `.txt`. Échecs retentés après 30 jours (`.hibiki/paroles.json`).

Identification : `identifier.py` compare l’empreinte (fpcalc) des morceaux sans clé `apple:` aux extraits iTunes, puis corrige titre, artiste, album, pochette et playlist.

Capot et écran : `capot.py` bloque la veille du capot (systemd-inhibit) pendant la lecture, relâche 5 s après la pause ; extinction par `hl.dsp.dpms` (Hyprland 0.57, Lua).

Chansons du PC : `trouveur.py` (au lancement puis toutes les 10 min ; disques internes ; doublons écartés au son ; cas douteux dans « Importer »), mémoire dans `.hibiki/ordinateur.db`.

Décor des playlists : `decor.py` (pochettes, teinte et nom japonais de l’artiste, calculés tout seuls).

Écoutes : `compteur.py` (30 s réellement écoutées, les sauts ne comptent pas), table `ecoutes`, page « Mes écoutes ».

Discord : `presence.py` parle à la prise locale `discord-ipc-N` (Vesktop/arRPC) ; `APPLI` = Application ID du portail Discord.

Style : disque japonais et manga (`Entete`, `Planche`, `Disque`, `Biais`, `Trame`, `Vertical`), police Reggae One (OFL) dans `ui/polices`.
Captures fidèles hors écran : `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=rhi QSG_RHI_BACKEND=opengl`.

Tests : `python3 tests/test_sources.py` ; essais avec internet dans un dossier jetable :
`dbus-run-session python3 tests/essai_gestion.py DOSSIER` (et `essai_reel.py`).

## Licence

GPL-3.0 (voir `LICENSE`). Police Reggae One : SIL OFL (`ui/polices/OFL.txt`).
