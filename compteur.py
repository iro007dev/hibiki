"""Compte les écoutes : une chanson compte après 30 s vraiment écoutées, ou la moitié si elle est très courte."""
import time

SEUIL = 30000   # ms
PAS = 15000     # la durée écoutée est notée au moins toutes les 15 s


class Compteur:
    def __init__(self, bib, compte):
        self.bib, self.compte = bib, compte   # compte(cle) est appelé à chaque nouvelle écoute
        self.nouveau(None)

    def nouveau(self, m, ms=0, ligne=None):
        """Un morceau commence. ms et ligne : ce qui était déjà compté avant une mise à jour de l'appli."""
        self.solder()
        self.m, self.ms, self.ligne, self._avant, self._note = m, ms, ligne, None, ms

    def position(self, p, joue):
        avant, self._avant = self._avant, p
        # Un saut dans la chanson n'est pas du temps écouté.
        if not self.m or not joue or avant is None or not 0 < p - avant <= 2000:
            return
        self.ms += p - avant
        if self.ligne is None:
            if self.ms >= min(SEUIL, (self.m["duree"] or 60) * 500):
                self.ligne, self._note = self.bib.noter_ecoute(self.m["cle"], self.ms // 1000), self.ms
                self.compte(self.m["cle"])
        elif self.ms - self._note >= PAS:
            self.solder()

    def solder(self):
        if getattr(self, "ligne", None) is not None and self.ms != self._note:
            self.bib.prolonger_ecoute(self.ligne, self.ms // 1000)
            self._note = self.ms

    def session(self):
        self.solder()
        return {"ms": self.ms, "ligne": self.ligne}
