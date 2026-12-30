"""Rend Hibiki visible des widgets, de la barre et des touches multimédia (MPRIS)."""
from gi.repository import Gio, GLib

NOM = "org.mpris.MediaPlayer2.hibiki"
XML = """<node>
<interface name="org.mpris.MediaPlayer2">
 <method name="Raise"/><method name="Quit"/>
 <property name="CanQuit" type="b" access="read"/><property name="CanRaise" type="b" access="read"/>
 <property name="HasTrackList" type="b" access="read"/><property name="Identity" type="s" access="read"/>
 <property name="DesktopEntry" type="s" access="read"/>
 <property name="SupportedUriSchemes" type="as" access="read"/>
 <property name="SupportedMimeTypes" type="as" access="read"/>
</interface>
<interface name="org.mpris.MediaPlayer2.Player">
 <method name="Next"/><method name="Previous"/><method name="Pause"/><method name="PlayPause"/>
 <method name="Stop"/><method name="Play"/>
 <method name="Seek"><arg name="Offset" type="x" direction="in"/></method>
 <method name="SetPosition"><arg name="TrackId" type="o" direction="in"/><arg name="Position" type="x" direction="in"/></method>
 <method name="OpenUri"><arg name="Uri" type="s" direction="in"/></method>
 <signal name="Seeked"><arg name="Position" type="x"/></signal>
 <property name="PlaybackStatus" type="s" access="read"/><property name="LoopStatus" type="s" access="readwrite"/>
 <property name="Rate" type="d" access="readwrite"/><property name="Shuffle" type="b" access="readwrite"/>
 <property name="Metadata" type="a{sv}" access="read"/><property name="Volume" type="d" access="readwrite"/>
 <property name="Position" type="x" access="read"/><property name="MinimumRate" type="d" access="read"/>
 <property name="MaximumRate" type="d" access="read"/><property name="CanGoNext" type="b" access="read"/>
 <property name="CanGoPrevious" type="b" access="read"/><property name="CanPlay" type="b" access="read"/>
 <property name="CanPause" type="b" access="read"/><property name="CanSeek" type="b" access="read"/>
 <property name="CanControl" type="b" access="read"/>
</interface></node>"""
CHEMIN, LECTEUR = "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player"


class Mpris:
    def __init__(self, app):
        self.app, self.con = app, None
        self.noeud = Gio.DBusNodeInfo.new_for_xml(XML)
        Gio.bus_own_name(Gio.BusType.SESSION, NOM, Gio.BusNameOwnerFlags.NONE, self._bus, None, None)

    def _bus(self, con, _nom):
        self.con = con
        for i in self.noeud.interfaces:
            con.register_object(CHEMIN, i, self._appel, self._lire, self._ecrire)

    def _appel(self, _c, _s, _p, _i, methode, args, inv):
        a = self.app
        if methode == "Raise": a.montrer.emit()
        elif methode == "Quit": a.quitter.emit()
        elif methode == "Next": a.suivant()
        elif methode == "Previous": a.precedent()
        elif methode == "Pause": a.pause()
        elif methode == "Play": a.lire()
        elif methode == "PlayPause": a.basculer()
        elif methode == "Stop": a.pause()
        elif methode == "Seek": a.aller(max(0, a.lecteur.position() + args.unpack()[0] // 1000))
        elif methode == "SetPosition": a.aller(args.unpack()[1] // 1000)
        inv.return_value(None)

    def _valeur(self, p):
        a = self.app
        m = a.morceau
        if p == "Metadata":
            d = {"mpris:trackid": GLib.Variant("o", f"/hibiki/{m['id']}" if m else "/org/mpris/MediaPlayer2/TrackList/NoTrack")}
            if m:
                d |= {"mpris:length": GLib.Variant("x", (a.lecteur.duration() or m["duree"] * 1000) * 1000),
                      "xesam:title": GLib.Variant("s", m["titre"]), "xesam:album": GLib.Variant("s", m["album"]),
                      "xesam:artist": GLib.Variant("as", [m["artiste"]]), "xesam:url": GLib.Variant("s", m["uri"])}
                if m["image"]:
                    d["mpris:artUrl"] = GLib.Variant("s", m["image"])
            return GLib.Variant("a{sv}", d)
        s = {"Identity": "Hibiki", "DesktopEntry": "hibiki",
             "PlaybackStatus": "Playing" if a.joue else "Paused" if m else "Stopped",
             "LoopStatus": ("None", "Playlist", "Track")[a.repetition]}
        if p in s: return GLib.Variant("s", s[p])
        if p.startswith("Supported"): return GLib.Variant("as", [])
        if p == "Position": return GLib.Variant("x", a.lecteur.position() * 1000)
        if p == "Volume": return GLib.Variant("d", a.volume)
        if p in ("Rate", "MinimumRate", "MaximumRate"): return GLib.Variant("d", 1.0)
        if p == "Shuffle": return GLib.Variant("b", a.aleatoire)
        if p == "HasTrackList": return GLib.Variant("b", False)
        if p in ("CanQuit", "CanRaise", "CanControl"): return GLib.Variant("b", True)
        return GLib.Variant("b", bool(m))

    def _lire(self, _c, _s, _p, _i, prop):
        return self._valeur(prop)

    def _ecrire(self, _c, _s, _p, _i, prop, v):
        if prop == "Volume": self.app.volume = v.unpack()
        elif prop == "Shuffle" and v.unpack() != self.app.aleatoire: self.app.basculerAleatoire()
        elif prop == "LoopStatus":
            self.app.repetition = {"None": 0, "Playlist": 1, "Track": 2}.get(v.unpack(), 0)
        return True

    def change(self, *props):
        if self.con:
            self.con.emit_signal(None, CHEMIN, "org.freedesktop.DBus.Properties", "PropertiesChanged",
                GLib.Variant("(sa{sv}as)", (LECTEUR, {p: self._valeur(p) for p in props}, [])))

    def saut(self, ms):
        if self.con:
            self.con.emit_signal(None, CHEMIN, LECTEUR, "Seeked", GLib.Variant("(x)", (ms * 1000,)))
