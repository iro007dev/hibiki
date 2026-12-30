import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import sources as s


def c(brut, chaine="", duree=200):
    return {"brut": brut, "chaine": chaine, "duree": duree}


class T(unittest.TestCase):
    def test_nettoyer(self):
        for brut, chaine, attendu in [
            ("Fally Ipupa - Bloqué (Clip Officiel)", "Fally Ipupa", ("Fally Ipupa", "Bloqué")),
            ("いきものがかり 『ブルーバード』Music Video", "x", ("いきものがかり", "ブルーバード")),
            ("Blinding Lights", "The Weeknd - Topic", ("The Weeknd", "Blinding Lights")),
            ("LiSA - Gurenge (Remix)", "a", ("LiSA", "Gurenge (Remix)")),
            ("Adele - Hello [Official Music Video] | HD", "AdeleVEVO", ("Adele", "Hello")),
        ]:
            self.assertEqual(s.nettoyer(brut, chaine), attendu)

    def test_nom_fichier(self):
        self.assertEqual(s.nom_fichier("AC/DC: ../x?"), "AC DC .. x")
        self.assertEqual(s.nom_fichier(".."), "Sans titre")
        self.assertLessEqual(len(s.nom_fichier("響" * 200).encode()), 120)

    def test_choisir(self):
        p = {"titre": "Hello", "artiste": "Adele", "duree": 295}
        bon = c("Adele - Hello (Audio)", "Adele", 296)
        self.assertIs(s.choisir(p, [c("Adele - Hello live", "Adele", 296), c("Hello cover", "X", 290), bon]), bon)
        self.assertIsNone(s.choisir(p, [c("Autre chose", "Y", 900)]))
        self.assertIsNone(s.choisir(p, []))
        self.assertIsNone(s.choisir(p, [c("Adele - Skyfall", "Adele", 295)]))

    def test_lrc(self):
        self.assertEqual(s.lire_lrc("[ar:x]\n[00:02.50]b\n[00:01.00][00:03.00]a"),
                         [{"t": 1000, "mots": "a"}, {"t": 2500, "mots": "b"}, {"t": 3000, "mots": "a"}])

    def test_spotify(self):
        ent = {"type": "playlist", "name": "P", "trackList": [
            {"uri": "spotify:track:1", "title": "A", "subtitle": "X,\u00a0Y", "duration": 61000}]}
        h = '<script id="__NEXT_DATA__" type="application/json">' + json.dumps(
            {"props": {"pageProps": {"state": {"data": {"entity": ent}}}}}) + "</script>"
        r = s.lire_spotify(h)
        self.assertEqual((r["titre"], r["pistes"][0]["artiste"], r["pistes"][0]["duree"]), ("P", "X, Y", 61))
        with self.assertRaises(s.Erreur):
            s.lire_spotify("<html>")


class Paroles(unittest.TestCase):
    def test_choix(self):
        def r(a, t, d, l="[00:01.00]x", p="x"):
            return {"artistName": a, "trackName": t, "duration": d, "syncedLyrics": l, "plainLyrics": p}
        c = s.choisir_paroles
        self.assertEqual(c("Anna", "Lily", 234, [r("Anna", "Lily", 235)]), ("[00:01.00]x", ".lrc"))
        self.assertEqual(c("Anna", "枝垂桜", 220, [r("Anna", "枝垂桜 - Shidarezakura", 210)]), ("x", ".txt"))
        self.assertEqual(c("ざらめ", "ただひとつ", 223, [r("zarame", "ただひとつ", 222)])[1], ".lrc")
        self.assertEqual(c("Anna", "Lily", 234, [r("Hanna Bo", "Lily", 234)])[1], "")
        self.assertEqual(c("Anna", "Lily", 234, [r("Anna", "Lily", 400)]), ("", ""))
        self.assertEqual(c("Anna", "Lily", 220, [r("Anna", "Lily", 210, p="")]), ("x", ".txt"))
        self.assertEqual(s.lire_texte("a\n\nb")[1], {"t": -1, "mots": ""})

    def test_artiste(self):
        v = lambda t, c, d=200: {"title": t, "channel": c, "duration": d}
        o = lambda *a: [x["title"] for x in s.videos_officielles("とた", "押して", 200, a)]
        self.assertEqual(o(v("押して / とた - Scarlet", "とた", 230), v("押して", "とた")), ["押して", "押して / とた - Scarlet"])
        self.assertEqual(o(v("押して", "un fan"), v("押して (Live)", "とた"), v("押してね", "とた"), v("押して", "とた", 400)), [])
        self.assertEqual(len(s.videos_officielles("Anna", "Lily", 200, [v("Lily / Anna", "Anna Official Channel")])), 1)

    def test_description(self):
        mots = [f"ligne {i}" for i in range(8)]
        d = "\n".join(["http://x", "[Lyric]", "titre", "作詞 作曲：とた", "", *mots, "", "[Video Credit]", "Cast: x"])
        self.assertEqual(s.paroles_description(d), "\n".join(mots))
        self.assertEqual(s.paroles_description("Lyricist: Tota\nComposer: Tota\n" + "\n".join(mots)), "")
        self.assertEqual(s.paroles_description("[Lyric]\nbientôt"), "")

    def test_vtt(self):
        v = "WEBVTT\n\n" + "\n\n".join(f"00:01:0{i}.500 --> 00:01:0{i + 1}.000\n<c>mot &amp; {i}</c>" for i in range(7))
        self.assertEqual(s.lire_lrc(s.lire_vtt(v))[1], {"t": 61500, "mots": "mot & 1"})


if __name__ == "__main__":
    unittest.main()
