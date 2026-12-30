"""Contraste du texte sur chaque fond : python3 test_couleurs.py DOSSIER_DES_FONDS"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import couleurs

pire = 99
for f in sorted(Path(sys.argv[1]).iterdir()):
    t = time.time(); p = couleurs.palette(f); t = time.time() - t
    px = couleurs.pixels(f)
    v = {n: couleurs.lisibilite(p[n], p["surface"], px, p["voile"]) for n in ("onSurface", "onSurfaceVariant", "outline", "primary")}
    print(f"{f.name[:22]:22} {'clair ' if couleurs.luminance(couleurs.rvb(p['surface'])) > .5 else 'sombre'} {p['primary']} {t:.2f}s voile {p['voile']}", {k: round(x, 1) for k, x in v.items()})
    pire = min(pire, v["onSurface"], v["onSurfaceVariant"], v["primary"])
print("pire contraste du texte :", round(pire, 2)); sys.exit(pire < 4.5)
