import QtQuick.Dialogs
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import QtQuick.Layouts

ApplicationWindow {
    id: f
    visible: true; width: 1120; height: 720; minimumWidth: 560; minimumHeight: 440
    title: m.titre ? m.titre + " · " + m.artiste : "Hibiki"
    color: c.surface
    palette { toolTipBase: c.inverseSurface; toolTipText: c.surface }
    readonly property var c: hibiki.couleurs
    readonly property var m: hibiki.enLecture
    readonly property bool etroit: width < 820
    readonly property bool clair: c.surface !== undefined && Qt.color(c.surface).hslLightness > 0.5
    property string page: "biblio"
    property bool grand: false

    readonly property bool image: hibiki.fond !== ""
    function voile(col, a) { return image ? Qt.alpha(col, a) : col }

    background: Item {
        Rectangle { anchors.fill: parent; color: f.c.surface }
        Image {
            anchors.fill: parent; source: hibiki.fond; fillMode: Image.PreserveAspectCrop; asynchronous: true
            sourceSize.width: Screen.width * Screen.devicePixelRatio
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 300 } }
        }
        Rectangle { anchors.fill: parent; visible: f.image; color: Qt.alpha(f.c.surface, f.c.voile || 0.8) }
    }

    function temps(ms) { const s = Math.floor(ms / 1000); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0") }
    function ouvrir(vue) { hibiki.voir(vue); page = "biblio"; grand = false; filtre.clear() }

    Connections {
        target: hibiki
        function onMessage(t) { avis.dire(t) }
        function onMontrer() { f.show(); f.raise(); f.requestActivate() }
    }
    onClosing: if (visible) Qt.quit()

    Shortcut { sequence: "Ctrl+F"; onActivated: { f.grand = false; (f.page === "chercher" ? recherche : (f.page = "biblio", filtre)).forceActiveFocus() } }
    Shortcut { sequence: "Ctrl+K"; onActivated: { f.grand = false; f.page = "chercher"; recherche.forceActiveFocus() } }
    Shortcut { sequence: "Ctrl+Right"; onActivated: hibiki.suivant() }
    Shortcut { sequence: "Ctrl+Left"; onActivated: hibiki.precedent() }
    Shortcut { sequence: "Escape"; onActivated: f.grand = false }
    Shortcut { sequence: "Ctrl+M"; onActivated: f.hide() }
    Shortcut { sequence: "Space"; enabled: !recherche.activeFocus && !filtre.activeFocus && !rangement.visible && !remplir.visible && !creation.visible; onActivated: hibiki.basculer() }

    component Lien: AbstractButton {
        id: l
        property string icone
        property bool choisi
        property int nombre: 0
        property var decor: null
        readonly property bool orne: !!decor && decor.images.length > 0
        readonly property color plein: orne && decor.teinte ? decor.teinte : f.c.primary
        readonly property color encre: orne && decor.encre ? decor.encre : f.c.onPrimary
        Layout.fillWidth: true; implicitHeight: 42; hoverEnabled: true; focusPolicy: Qt.TabFocus
        Accessible.name: text
        ToolTip.visible: f.etroit && hovered; ToolTip.text: text
        background: Item {
            Biais {
                anchors.fill: parent; anchors.leftMargin: 5; anchors.rightMargin: 5; color: l.choisi ? l.plein : f.c.onSurface
                opacity: l.choisi ? 1 : l.hovered ? 0.09 : l.visualFocus ? 0.18 : 0
            }
        }
        contentItem: RowLayout {
            spacing: 12
            Icone { visible: !l.orne; text: l.icone; taille: 21; Layout.leftMargin: f.etroit ? 0 : 12; Layout.fillWidth: f.etroit
                    color: l.choisi ? f.c.onPrimary : f.c.onSurfaceVariant }
            Item { // trois pochettes en éventail, qui s'ouvre au survol
                id: ev
                visible: l.orne; implicitWidth: 38; implicitHeight: 34; Layout.leftMargin: f.etroit ? 0 : 10; Layout.alignment: f.etroit ? Qt.AlignHCenter : Qt.AlignVCenter
                property real ouvert: l.hovered || l.choisi || l.visualFocus ? 1 : 0
                Behavior on ouvert { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                Repeater {
                    model: l.orne ? l.decor.images : []
                    Rectangle {
                        required property string modelData
                        required property int index
                        readonly property int cote: index === 1 ? -1 : index === 2 ? 1 : 0
                        z: -index; width: 26; height: 26; y: 4 + Math.abs(cote) * 1; x: 6 + cote * (f.etroit ? 2 : 4 + 3 * ev.ouvert); rotation: cote * (f.etroit ? 6 : 7 + 8 * ev.ouvert)
                        radius: 2; color: index ? f.c.surfaceContainerHighest : l.plein; antialiasing: true
                        Image { anchors.fill: parent; anchors.margins: 1; source: parent.modelData; asynchronous: true; fillMode: Image.PreserveAspectCrop; sourceSize.height: 72; mipmap: true; antialiasing: true }
                    }
                }
            }
            Text { visible: !f.etroit; text: l.text; textFormat: Text.PlainText; elide: Text.ElideRight; Layout.fillWidth: true; font.pixelSize: 14
                   font.weight: l.choisi ? Font.DemiBold : Font.Normal; color: l.choisi ? l.encre : f.c.onSurface }
            Text { visible: !f.etroit && l.nombre > 0; text: l.nombre; font.pixelSize: 12; Layout.rightMargin: 12; color: l.choisi ? l.encre : f.c.onSurfaceVariant }
        }
    }

    ColumnLayout {
        anchors.fill: parent; spacing: 0
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0

            // ---------- menu ----------
            Rectangle {
                Layout.fillHeight: true; Layout.preferredWidth: f.etroit ? 66 : 224; color: f.voile(f.c.surfaceContainerLow, 0.5)
                Rectangle { // l'obi : bande de papier des disques japonais
                    id: obi
                    width: parent.width; height: f.etroit ? 66 : 104; color: f.c.primary; clip: true
                    Trame { anchors.fill: parent; encre: f.c.onPrimary; opacity: 0.2 }
                    Titre { id: sceau; text: "響"; font.pixelSize: f.etroit ? 38 : 66; color: f.c.onPrimary; elide: Text.ElideNone; anchors.verticalCenter: parent.verticalCenter
                            x: f.etroit ? (parent.width - width) / 2 : 18 }
                    Column {
                        visible: !f.etroit; anchors.left: sceau.right; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter
                        Titre { text: "Hibiki"; font.pixelSize: 27; color: f.c.onPrimary }
                        Titre { text: "ひびき"; font.pixelSize: 14; color: f.c.onPrimary }
                    }
                }
                ColumnLayout {
                    anchors { fill: parent; topMargin: obi.height + 14; leftMargin: 8; rightMargin: 8; bottomMargin: 12 }
                    spacing: 4
                    Lien { text: "Ma musique"; icone: "library_music"; choisi: f.page === "biblio" && hibiki.vue === "tout"; onClicked: f.ouvrir("tout") }
                    Lien { text: "Favoris"; icone: "favorite"; choisi: f.page === "biblio" && hibiki.vue === "favoris"; onClicked: f.ouvrir("favoris") }
                    Lien { text: "Mes écoutes"; icone: "bar_chart"; choisi: f.page === "ecoutes"; onClicked: { f.page = "ecoutes"; f.grand = false } }
                    Lien { text: "Trouver"; icone: "search"; choisi: f.page === "chercher"; onClicked: { f.page = "chercher"; f.grand = false; recherche.forceActiveFocus() } }
                    Lien { text: "Téléchargements"; icone: "download"; nombre: hibiki.enCours; choisi: f.page === "telech"; onClicked: { f.page = "telech"; f.grand = false } }
                    RowLayout {
                        visible: !f.etroit; spacing: 0; Layout.topMargin: 10; Layout.leftMargin: 14; Layout.rightMargin: 6
                        Titre { text: "Playlists"; font.pixelSize: 16; color: f.c.primary; Layout.fillWidth: true }
                        Bouton { icone: "add"; taille: 20; teinte: f.c.primary; aide: "Créer une playlist"; onClicked: creation.ouvrir() }
                    }
                    Lien { visible: f.etroit; text: "Créer une playlist"; icone: "add"; onClicked: creation.ouvrir() }
                    ListView {
                        id: listePl
                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 2
                        model: hibiki.playlists
                        ScrollBar.vertical: Defilement { id: bpl }
                        delegate: Lien {
                            required property var modelData
                            width: ListView.view.width - (bpl.size < 1 ? 16 : 0); text: modelData.nom; icone: "queue_music"; nombre: modelData.nb; decor: modelData.decor
                            choisi: f.page === "biblio" && hibiki.vue === "pl:" + modelData.id; onClicked: f.ouvrir("pl:" + modelData.id)
                        }
                    }
                    Lien { text: "Fonds"; icone: "wallpaper"; choisi: f.page === "fonds"; onClicked: { f.page = "fonds"; f.grand = false } }
                    Lien { text: "Ouvrir le dossier"; icone: "folder_open"; onClicked: hibiki.ouvrirDossier() }
                }
            }

            // ---------- pages ----------
            StackLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                currentIndex: ["biblio", "ecoutes", "chercher", "telech", "fonds"].indexOf(f.page)

                Item { // bibliothèque
                    readonly property var pl: hibiki.playlists.find(p => "pl:" + p.id === hibiki.vue)
                    id: pBiblio
                    FileDialog {
                        id: choixFichiers
                        title: "Importer de la musique"; fileMode: FileDialog.OpenFiles
                        nameFilters: ["Musique (*.m4a *.mp3 *.flac *.wav *.ogg *.opus *.aac *.aiff *.wma)"]
                        onAccepted: hibiki.importer(selectedFiles)
                    }
                    DropArea { anchors.fill: parent; onDropped: d => { if (d.hasUrls) { hibiki.importer(d.urls); d.accept() } } }
                    ColumnLayout {
                        anchors.fill: parent; spacing: 14
                        Entete {
                            Layout.fillWidth: true; grand: f.height > 560
                            titre: pBiblio.pl ? pBiblio.pl.nom : hibiki.vue === "favoris" ? "Favoris" : "Ma musique"
                            decor: pBiblio.pl ? pBiblio.pl.decor : null
                            signe: pBiblio.pl ? pBiblio.pl.decor.signe || "曲集" : hibiki.vue === "favoris" ? "好き" : "音楽"
                            detail: hibiki.entete.texte; images: hibiki.entete.images
                            BoutonTexte { text: "Lire"; icone: "play_arrow"; plein: true; enabled: hibiki.biblio.count > 0; onClicked: hibiki.toutJouer(false) }
                            BoutonTexte { text: "Mélanger"; icone: "shuffle"; visible: f.width > (pBiblio.pl ? 1080 : 760); enabled: hibiki.biblio.count > 0; onClicked: hibiki.toutJouer(true) }
                            BoutonTexte { text: "Ajouter"; icone: "playlist_add"; visible: !!pBiblio.pl; onClicked: remplir.ouvrir(pBiblio.pl) }
                            BoutonTexte { text: "Importer"; icone: "upload_file"; visible: !pBiblio.pl || f.width >= 1330; onClicked: importation.open() }
                            Bouton { visible: !!pBiblio.pl; icone: "delete_sweep"; aide: "Supprimer la playlist (les morceaux restent)"
                                     onClicked: hibiki.supprimerPlaylist(pBiblio.pl.id) }
                        }
                        Champ { id: filtre; Layout.fillWidth: true; Layout.leftMargin: 22; Layout.rightMargin: 22; placeholderText: "Filtrer par titre, artiste ou album"; icone: "filter_list"
                                onTextChanged: hibiki.filtrer(text) }
                        ListView {
                            id: lb
                            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: hibiki.biblio; bottomMargin: 14
                            ScrollBar.vertical: Defilement {}
                            delegate: Rangee {
                                id: rb
                                required property var d
                                required property int index
                                width: ListView.view.width - 20; image: d.image; titre: d.titre; duree: d.duree; numero: index + 1
                                sous: d.artiste + (d.album ? "  ·  " + d.album : ""); active: f.m.id === d.id
                                onChoisi: active ? hibiki.basculer() : hibiki.jouer(d.id)
                                onClicDroit: rangement.ouvrir(d)
                                Text { visible: rb.d.ecoutes > 0 && f.width >= 820; text: rb.d.ecoutes + " ×"; font.pixelSize: 13; color: f.c.onSurfaceVariant; Layout.rightMargin: 4
                                       HoverHandler { id: sv }
                                       ToolTip.visible: sv.hovered; ToolTip.delay: 600; ToolTip.text: "Écoutée " + rb.d.ecoutes + " fois" }
                                Bouton { icone: "favorite"; taille: 19; aide: rb.d.favori ? "Retirer des favoris" : "Ajouter aux favoris"
                                         teinte: rb.d.favori ? f.c.primary : f.c.outline; opacity: rb.d.favori || rb.survol || activeFocus ? 1 : 0; onClicked: hibiki.aimer(rb.d.id) }
                                Bouton { icone: "playlist_add"; taille: 21; teinte: f.c.outline; aide: "Ajouter à une playlist"; opacity: rb.survol || activeFocus ? 1 : 0; onClicked: rangement.ouvrir(rb.d) }
                                Bouton { visible: !!pBiblio.pl; icone: "playlist_remove"; taille: 21; teinte: f.c.outline; aide: "Retirer de cette playlist"; opacity: rb.survol || activeFocus ? 1 : 0
                                         onClicked: hibiki.classer(rb.d.id, pBiblio.pl.id, false) }
                                Bouton { icone: "delete"; taille: 19; teinte: f.c.outline; aide: "Supprimer le fichier"; opacity: rb.survol || activeFocus ? 1 : 0; onClicked: { confirmer.d = rb.d; confirmer.open() } }
                            }
                            Vide {
                                anchors.centerIn: parent; visible: lb.count === 0
                                icone: filtre.text ? "search_off" : hibiki.vue === "favoris" ? "favorite" : "library_music"
                                titre: filtre.text ? "Aucun morceau ne correspond" : hibiki.vue === "favoris" ? "Pas encore de favoris" : pBiblio.pl ? "Cette playlist est vide" : "Rien ici pour l'instant"
                                texte: filtre.text ? "Essaie un autre mot." : hibiki.vue === "favoris" ? "Clique sur le cœur d'un morceau pour le retrouver ici."
                                       : pBiblio.pl ? "Clique sur « Ajouter » en haut pour y mettre des chansons."
                                       : "Va dans « Trouver », télécharge un morceau, et il restera ici même sans internet."
                            }
                        }
                    }
                }

                Item { // écoutes
                    id: pEcoutes
                    property int jours: 0
                    property var e: ({ total: 0, texte: "", chansons: [], artistes: [] })
                    readonly property bool ici: f.page === "ecoutes"
                    function lire() {
                        if (!ici) return
                        const haut = le.contentY <= 1 - le.entete, y = le.contentY
                        e = hibiki.ecoutes(jours)
                        if (haut) Qt.callLater(le.positionViewAtBeginning); else le.contentY = y
                    }
                    onIciChanged: lire()
                    onJoursChanged: { lire(); Qt.callLater(le.positionViewAtBeginning) }
                    Component.onCompleted: lire()
                    Connections { target: hibiki; function onEcoutesChange() { pEcoutes.lire() } }
                    ColumnLayout {
                        anchors.fill: parent; spacing: 14
                        Entete {
                            Layout.fillWidth: true; grand: f.height > 560; titre: "Mes écoutes"; signe: "記録"; detail: pEcoutes.e.texte
                            images: pEcoutes.e.chansons.map(m => m.image).filter((x, i, l) => x && l.indexOf(x) === i).slice(0, 6)
                            Repeater {
                                model: [[7, "7 jours"], [30, "30 jours"], [0, "Tout"]]
                                BoutonTexte { required property var modelData; text: modelData[1]; plein: pEcoutes.jours === modelData[0]; onClicked: pEcoutes.jours = modelData[0] }
                            }
                        }
                        ListView {
                            id: le
                            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: pEcoutes.e.chansons; bottomMargin: 14
                            ScrollBar.vertical: Defilement {}
                            property real entete: 0  // hauteur de l'en-tête, qui grandit après coup
                            header: ColumnLayout {
                                onHeightChanged: { if (le.contentY <= 1 - le.entete) Qt.callLater(le.positionViewAtBeginning); le.entete = height }
                                visible: pEcoutes.e.total > 0; width: le.width - 20; height: visible ? implicitHeight : 0; spacing: 8
                                Titre { text: "Artistes"; font.pixelSize: 18; color: f.c.primary; Layout.leftMargin: 24 }
                                Repeater {
                                    model: pEcoutes.e.artistes
                                    RowLayout {
                                        id: ra
                                        required property var modelData
                                        spacing: 12; Layout.leftMargin: 24; Layout.rightMargin: 18
                                        Text { text: ra.modelData.nom; textFormat: Text.PlainText; font.pixelSize: 14; color: f.c.onSurface; elide: Text.ElideRight; Layout.preferredWidth: f.etroit ? 96 : 150 }
                                        Item {
                                            Layout.fillWidth: true; implicitHeight: 16
                                            Biais { height: parent.height; width: Math.max(14, parent.width * ra.modelData.n / pEcoutes.e.artistes[0].n); color: f.c.primary }
                                        }
                                        Text { text: ra.modelData.n; font.pixelSize: 13; font.features: { "tnum": 1 }; color: f.c.onSurfaceVariant; horizontalAlignment: Text.AlignRight; Layout.preferredWidth: 36 }
                                    }
                                }
                                Titre { text: "Chansons"; font.pixelSize: 18; color: f.c.primary; Layout.leftMargin: 24; Layout.topMargin: 14; Layout.bottomMargin: 4 }
                            }
                            delegate: Rangee {
                                id: re
                                required property var modelData
                                required property int index
                                width: ListView.view.width - 20; image: modelData.image; titre: modelData.titre; sous: modelData.artiste; numero: index + 1
                                active: f.m.id === modelData.id; onChoisi: active ? hibiki.basculer() : hibiki.jouerEcoutes(modelData.id, pEcoutes.jours); onClicDroit: rangement.ouvrir(modelData)
                                Text { text: re.modelData.ecoutes + (re.modelData.ecoutes > 1 ? " écoutes" : " écoute"); font.pixelSize: 13; color: f.c.onSurfaceVariant }
                            }
                            Vide { anchors.centerIn: parent; visible: le.count === 0; icone: "bar_chart"; titre: "Aucune écoute pour l'instant"; texte: "Une chanson compte dès que tu l'as écoutée 30 secondes." }
                        }
                    }
                }

                Item { // recherche
                    ColumnLayout {
                        anchors.fill: parent; spacing: 14
                        Entete { Layout.fillWidth: true; titre: "Trouver"; signe: "探す"; detail: "Cherche un titre ou colle un lien" }
                        RowLayout {
                            spacing: 14; Layout.leftMargin: 22; Layout.rightMargin: 26
                            Champ { id: recherche; Layout.fillWidth: true; placeholderText: "Titre, artiste, ou lien YouTube, Spotify, SoundCloud, Jamendo"
                                    onAccepted: hibiki.chercher(text, choixSource.source) }
                            BoutonTexte { text: "Chercher"; plein: true; enabled: recherche.text.trim() !== ""; onClicked: recherche.accepted() }
                        }
                        Row {
                            id: choixSource
                            Layout.leftMargin: 26
                            property string source: "youtube"
                            spacing: 8
                            Repeater {
                                model: [["youtube", "YouTube"], ["soundcloud", "SoundCloud"], ["archive", "Internet Archive"]]
                                BoutonTexte {
                                    required property var modelData
                                    implicitHeight: 32; text: modelData[1]; icone: choixSource.source === modelData[0] ? "check" : ""
                                    opacity: choixSource.source === modelData[0] ? 1 : 0.65
                                    onClicked: { choixSource.source = modelData[0]; if (recherche.text.trim()) recherche.accepted() }
                                }
                            }
                        }
                        RowLayout {
                            visible: hibiki.titreResultats !== ""; spacing: 12; Layout.leftMargin: 22; Layout.rightMargin: 26
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 2
                                Text { text: hibiki.titreResultats; textFormat: Text.PlainText; font.pixelSize: 18; font.weight: Font.DemiBold; color: f.c.onSurface; elide: Text.ElideRight; Layout.fillWidth: true }
                                Text { text: hibiki.resultats.count + " titres" + (hibiki.noteResultats ? ". " + hibiki.noteResultats : ""); font.pixelSize: 13
                                       color: f.c.onSurfaceVariant; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            }
                            BoutonTexte { text: "Tout télécharger"; icone: "download"; plein: true; onClicked: { hibiki.toutTelecharger(); f.page = "telech" } }
                        }
                        ListView {
                            id: lr
                            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: hibiki.resultats; bottomMargin: 14
                            ScrollBar.vertical: Defilement {}
                            delegate: Rangee {
                                id: rr
                                required property var d
                                width: ListView.view.width - 20; image: d.vignette; titre: d.titre; duree: d.duree; cliquable: false
                                sous: d.artiste + (d.chaine && d.chaine !== d.artiste ? "  ·  " + d.chaine : "")
                                Bouton {
                                    icone: rr.d.etat === "fini" ? "check_circle" : rr.d.etat === "" || rr.d.etat === "erreur" ? "download" : "hourglass_top"
                                    teinte: f.c.primary; enabled: rr.d.etat === "" || rr.d.etat === "erreur"
                                    aide: rr.d.etat === "" ? "Télécharger" : rr.d.etat === "erreur" ? "Réessayer" : ""
                                    onClicked: hibiki.telecharger(rr.d.cle)
                                }
                            }
                            BusyIndicator { anchors.centerIn: parent; running: hibiki.recherche; palette.dark: f.c.primary }
                            Vide {
                                anchors.centerIn: parent; visible: lr.count === 0 && !hibiki.recherche
                                icone: hibiki.erreurRecherche ? "sentiment_dissatisfied" : "travel_explore"
                                titre: hibiki.erreurRecherche ? "Ça n'a pas marché" : "Cherche un titre ou colle un lien"
                                texte: hibiki.erreurRecherche || "Un lien de playlist YouTube ou Spotify récupère tous ses titres d'un coup."
                            }
                        }
                    }
                }

                Item { // téléchargements
                    ColumnLayout {
                        anchors.fill: parent; spacing: 14
                        Entete {
                            Layout.fillWidth: true; titre: "Téléchargements"; signe: "保存"; implicitHeight: 128
                            BoutonTexte { text: "Retirer les terminés"; visible: lt.count > 0; onClicked: hibiki.nettoyerFinis() }
                        }
                        ListView {
                            id: lt
                            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: hibiki.telechargements; bottomMargin: 14
                            ScrollBar.vertical: Defilement {}
                            delegate: Rangee {
                                id: rt
                                required property var d
                                width: ListView.view.width - 20; image: d.vignette; titre: d.titre; cliquable: false
                                sous: d.etat === "erreur" ? d.erreur : d.artiste + "  ·  " + ({ attente: "en attente", recherche: "recherche du morceau", pause: "en pause (internet ou YouTube), reprise automatique",
                                      telecharge: Math.round(d.part * 100) + " %", finition: "pochette et paroles", fini: "prêt" })[d.etat]
                                Bouton { visible: rt.d.etat === "erreur"; icone: "refresh"; aide: "Réessayer"; teinte: f.c.primary; onClicked: hibiki.reessayer(rt.d.cle) }
                                Icone { visible: rt.d.etat === "fini"; text: "check_circle"; color: f.c.primary; Layout.rightMargin: 9 }
                                Bouton { visible: rt.d.etat !== "fini"; icone: "close"; aide: rt.d.etat === "erreur" ? "Retirer" : "Annuler"; onClicked: hibiki.annuler(rt.d.cle) }
                                Rectangle {
                                    parent: rt; visible: rt.d.etat === "telecharge"
                                    x: 84; y: 57; height: 3; width: (rt.width - 104) * rt.d.part; color: f.c.primary
                                }
                            }
                            Vide { anchors.centerIn: parent; visible: lt.count === 0; icone: "download"; titre: "Aucun téléchargement"
                                   texte: "Si tu fermes Hibiki avant la fin, il reprendra au prochain lancement." }
                        }
                    }
                }

                Item { // images de fond
                    ColumnLayout {
                        anchors.fill: parent; spacing: 14
                        Entete {
                            Layout.fillWidth: true; titre: "Fonds"; signe: "背景"; implicitHeight: 128
                            BoutonTexte { text: "Sans image"; icone: f.image ? "" : "check"; onClicked: hibiki.choisirFond("") }
                            BoutonTexte { text: "Ajouter les miennes"; icone: "folder_open"; visible: f.width > 700; onClicked: hibiki.ouvrirFonds() }
                        }
                        GridView {
                            id: gf
                            readonly property int colonnes: Math.max(2, Math.floor((width - 18) / 250))
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.leftMargin: 18; clip: true; bottomMargin: 14
                            rightMargin: 18; cellWidth: (width - 18) / colonnes; cellHeight: cellWidth * 0.5625
                            model: f.page === "fonds" ? hibiki.fonds : []
                            ScrollBar.vertical: Defilement {}
                            delegate: AbstractButton {
                                id: vf
                                required property var modelData
                                readonly property bool choisi: hibiki.fond === modelData.image
                                width: gf.cellWidth; height: gf.cellHeight; hoverEnabled: true
                                Accessible.name: modelData.nom
                                onClicked: hibiki.choisirFond(modelData.nom)
                                Pochette { anchors.fill: parent; anchors.margins: 6; source: vf.modelData.image; rayon: 3 }
                                Rectangle {
                                    anchors.fill: parent; anchors.margins: 3; radius: 5; color: "transparent"
                                    border.width: 3; border.color: f.c.primary; opacity: vf.choisi ? 1 : vf.hovered || vf.visualFocus ? 0.5 : 0
                                }
                            }
                        }
                    }
                }
            }
        }

        // ---------- lecteur ----------
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 92; color: f.voile(f.c.surfaceContainer, 0.6); z: 3
            Curseur {
                id: barre
                anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: -11 }
                padding: 0; to: Math.max(1, (f.m.duree || 0) * 1000); enabled: !!f.m.id
                Accessible.name: "Position dans le morceau"
                onMoved: hibiki.aller(value)
                Binding on value { value: hibiki.position; when: !barre.pressed }
            }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16; anchors.topMargin: 6; spacing: 12
                Item {
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                    RowLayout {
                        anchors.fill: parent; spacing: 13
                        Item {
                            Layout.preferredWidth: 62; Layout.preferredHeight: 62
                            Pochette { source: f.m.image || ""; anchors.fill: parent; rayon: 3 }
                            Rectangle { width: 9; height: parent.height; color: f.c.primary }
                        }
                        ColumnLayout {
                            spacing: 2
                            Text { text: f.m.titre || "Rien en lecture"; textFormat: Text.PlainText; font.pixelSize: 15; font.weight: Font.DemiBold; color: f.c.onSurface; elide: Text.ElideRight; Layout.fillWidth: true }
                            Text { text: f.m.artiste || ""; textFormat: Text.PlainText; font.pixelSize: 13; color: f.c.onSurfaceVariant; elide: Text.ElideRight; Layout.fillWidth: true }
                        }
                    }
                    MouseArea { anchors.fill: parent; enabled: !!f.m.id; cursorShape: Qt.PointingHandCursor; onClicked: f.grand = !f.grand }
                }
                RowLayout {
                    spacing: 6
                    Bouton { icone: "shuffle"; visible: !f.etroit; teinte: hibiki.aleatoire ? f.c.primary : f.c.outline; aide: hibiki.aleatoire ? "Lecture aléatoire activée" : "Lecture aléatoire"; onClicked: hibiki.basculerAleatoire() }
                    Bouton { icone: "skip_previous"; taille: 28; aide: "Précédent"; onClicked: hibiki.precedent() }
                    Bouton { icone: hibiki.joue ? "pause" : "play_arrow"; taille: 30; plein: true; aide: hibiki.joue ? "Pause" : "Lire"; onClicked: hibiki.basculer() }
                    Bouton { icone: "skip_next"; taille: 28; aide: "Suivant"; onClicked: hibiki.suivant() }
                    Bouton { icone: hibiki.repetition === 2 ? "repeat_one" : "repeat"; visible: !f.etroit; teinte: hibiki.repetition ? f.c.primary : f.c.outline
                             aide: ["Répéter", "Répète toute la liste", "Répète ce morceau"][hibiki.repetition]; onClicked: hibiki.changerRepetition() }
                }
                RowLayout {
                    Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 6
                    Item { Layout.fillWidth: true }
                    Text { visible: !!f.m.id && (f.width >= 920 || (f.etroit && f.width >= 640)); text: f.temps(hibiki.position) + " / " + f.temps((f.m.duree || 0) * 1000); font.pixelSize: 13; font.features: { "tnum": 1 }; color: f.c.onSurfaceVariant }
                    Bouton { icone: "favorite"; visible: !!f.m.id && f.width >= 1000; teinte: f.m.favori ? f.c.primary : f.c.outline; aide: "Favori"; onClicked: hibiki.aimer(f.m.id) }
                    Bouton { icone: "playlist_add"; visible: !!f.m.id && f.width >= 1180; aide: "Ajouter à une playlist"; onClicked: rangement.ouvrir(f.m) }
                    Bouton { icone: "lyrics"; enabled: !!f.m.id; teinte: f.grand ? f.c.primary : f.c.onSurfaceVariant; aide: "Paroles"; onClicked: f.grand = !f.grand }
                    Bouton { id: lune; icone: "bedtime"; aide: hibiki.discordPret ? "Nuit, capot et Discord" : "Nuit et capot"; teinte: nuit.visible ? f.c.primary : f.c.onSurfaceVariant; onClicked: nuit.visible ? nuit.close() : nuit.open()
                        Popup {
                            id: nuit
                            x: parent.width - width; y: -height - 14; width: 330; padding: 8; closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                            background: Rectangle { radius: 4; color: f.c.surfaceContainerHigh; border.width: 2; border.color: f.c.primary }
                            contentItem: ColumnLayout {
                                spacing: 2
                                Repeater {
                                    model: [["dark_mode", "Éteindre l'écran", "La musique continue. Bouge la souris pour rallumer."],
                                            [hibiki.capot ? "check_box" : "check_box_outline_blank", "Écouter capot fermé", "Le PC reste allumé tant que ça joue. Pause s'il chauffe trop ou sous 15 % de batterie."]]
                                           .concat(hibiki.discordPret ? [[hibiki.surDiscord ? "check_box" : "check_box_outline_blank", "Montrer sur Discord", "Tes amis voient la chanson que tu écoutes."]] : [])
                                    AbstractButton {
                                        id: cn
                                        required property var modelData
                                        required property int index
                                        Layout.fillWidth: true; hoverEnabled: true; focusPolicy: Qt.TabFocus; padding: 10; text: modelData[1]
                                        onClicked: if (index === 2) hibiki.basculerDiscord(); else if (index) hibiki.basculerCapot(); else { nuit.close(); hibiki.eteindreEcran() }
                                        background: Biais { color: f.c.onSurface; opacity: cn.hovered || cn.visualFocus ? 0.09 : 0 }
                                        contentItem: RowLayout {
                                            spacing: 12
                                            Icone { text: cn.modelData[0]; color: f.c.primary; Layout.leftMargin: 6 }
                                            ColumnLayout {
                                                spacing: 2
                                                Text { text: cn.text; font.pixelSize: 15; font.weight: Font.DemiBold; color: f.c.onSurface }
                                                Text { text: cn.modelData[2]; font.pixelSize: 12; color: f.c.onSurfaceVariant; wrapMode: Text.Wrap; Layout.fillWidth: true }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    Icone { visible: !f.etroit; text: hibiki.volume > 0 ? "volume_up" : "volume_off"; taille: 20; color: f.c.onSurfaceVariant }
                    Curseur { visible: !f.etroit; Layout.preferredWidth: f.width < 1200 ? 72 : 96; value: hibiki.volume; Accessible.name: "Volume"; onMoved: hibiki.volume = value }
                    Bouton { icone: "minimize"; aide: "Réduire : la musique continue. Relance Hibiki pour le rouvrir."; onClicked: f.hide() }
                }
            }
        }
    }

    // ---------- grande vue : pochette et paroles ----------
    Item {
        id: vue
        width: parent.width; height: parent.height - 92; clip: true
        opacity: f.grand ? 1 : 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Rectangle { anchors.fill: parent; color: f.c.surface }
        MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} }
        Image {
            anchors.fill: parent; source: f.m.image || ""; fillMode: Image.PreserveAspectCrop; sourceSize.width: 200; opacity: f.clair ? 0.3 : 0.45
            layer.enabled: vue.visible
            layer.effect: MultiEffect { blurEnabled: true; blur: 1; blurMax: 64; blurMultiplier: 1.5; brightness: f.clair ? 0.3 : -0.25; autoPaddingEnabled: false }
        }
        Trame { anchors.right: parent.right; width: parent.width * 0.5; height: parent.height; opacity: 0.14; pas: 14 }
        Bouton { icone: "keyboard_arrow_down"; taille: 28; aide: "Réduire"; teinte: f.c.onSurface; x: 14; y: 14; z: 2; onClicked: f.grand = false }
        RowLayout {
            anchors.fill: parent; anchors.margins: 48; spacing: 48
            ColumnLayout {
                visible: !f.etroit || lp.count === 0
                Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 6
                Item { Layout.fillHeight: true }
                Disque {
                    readonly property int taille: Math.max(120, Math.min(400, vue.height - 210, (vue.width - 144) / (lp.count ? 2 : 1) / 1.36))
                    source: f.m.image || ""; artiste: f.m.artiste || ""; tourne: hibiki.joue && vue.visible; visible: vue.visible
                    Layout.preferredHeight: taille; Layout.preferredWidth: taille * 1.36; Layout.alignment: Qt.AlignHCenter
                }
                Titre { text: f.m.titre || ""; Layout.topMargin: 20; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; maximumLineCount: 2
                       font.pixelSize: 30 }
                Text { text: f.m.artiste || ""; textFormat: Text.PlainText; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; font.pixelSize: 16; color: f.c.onSurfaceVariant }
                Text { visible: lp.count === 0; text: hibiki.chercheParoles ? "Je cherche les paroles…" : "Pas de paroles pour ce morceau"; Layout.topMargin: 10; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 14; color: f.c.onSurfaceVariant }
                RowLayout {
                    visible: lp.count === 0 && !!f.m.id; Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 10; spacing: 10
                    BoutonTexte { text: "Chercher"; icone: "search"; enabled: !hibiki.chercheParoles; onClicked: hibiki.chercherParoles() }
                    BoutonTexte { text: "Voir en ligne"; icone: "open_in_new"; onClicked: hibiki.voirParoles() }
                    BoutonTexte { text: "Coller"; icone: "content_paste"; onClicked: hibiki.collerParoles() }
                }
                Item { Layout.fillHeight: true }
            }
            ListView {
                id: lp
                visible: count > 0
                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true; clip: true
                ScrollBar.vertical: Defilement {}
                model: hibiki.paroles; spacing: hibiki.calees ? 18 : 8; currentIndex: hibiki.ligne
                preferredHighlightBegin: height * 0.38; preferredHighlightEnd: height * 0.38 + 40
                highlightRangeMode: ListView.ApplyRange; highlightMoveDuration: 350
                delegate: Text {
                    id: ligne
                    required property var modelData
                    required property int index
                    readonly property bool ici: index === hibiki.ligne
                    width: ListView.view.width - 24; wrapMode: Text.Wrap; textFormat: Text.PlainText
                    text: modelData.mots || (hibiki.calees ? "♪" : " "); font.pixelSize: 24; font.weight: ici ? Font.Bold : Font.Medium
                    color: ici ? f.c.primary : f.c.onSurface; opacity: ici ? 1 : hibiki.calees ? 0.62 : 0.88
                    transformOrigin: Item.Left; scale: ici ? Math.min(1.22, width / Math.max(1, contentWidth)) : 1
                    Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                    Behavior on opacity { NumberAnimation { duration: 200 } }
                    MouseArea { anchors.fill: parent; enabled: hibiki.calees; cursorShape: Qt.PointingHandCursor; onClicked: hibiki.aller(ligne.modelData.t) }
                }
            }
        }
    }

    Dialog { // nouvelle playlist vide
        id: creation
        function ouvrir() { nomPl.clear(); open(); nomPl.forceActiveFocus() }
        function creer() {
            const p = hibiki.creerPlaylist(nomPl.text)
            if (p) { close(); f.ouvrir("pl:" + p) }
        }
        anchors.centerIn: Overlay.overlay; modal: true; padding: 24; width: Math.min(420, f.width - 40)
        background: Rectangle { radius: 4; color: f.c.surfaceContainerHigh; border.width: 2; border.color: f.c.primary }
        contentItem: ColumnLayout {
            spacing: 14
            Titre { text: "Nouvelle playlist"; font.pixelSize: 22; color: f.c.primary; Layout.fillWidth: true }
            Champ { id: nomPl; icone: "queue_music"; placeholderText: "Nom de la playlist"; maximumLength: 60; Layout.fillWidth: true; onAccepted: creation.creer() }
            RowLayout {
                Layout.alignment: Qt.AlignRight; spacing: 8
                BoutonTexte { text: "Annuler"; onClicked: creation.close() }
                BoutonTexte { text: "Créer"; plein: true; enabled: nomPl.text.trim() !== ""; onClicked: creation.creer() }
            }
        }
    }

    Dialog { // ranger un morceau dans les playlists
        id: rangement
        property var d: ({})
        property var dedans: []
        function relire() { dedans = hibiki.playlistsDe(d.id) }
        function basculer(p, oui) { // la liste se reconstruit : on garde sa position
            const y = lpl.contentY
            hibiki.classer(d.id, p, oui); relire(); lpl.contentY = y
        }
        function ouvrir(m) { d = m; relire(); nouvelle.clear(); open() }
        function creer() { if (nouvelle.text.trim()) { hibiki.nouvellePlaylist(d.id, nouvelle.text); nouvelle.clear(); relire() } }
        anchors.centerIn: Overlay.overlay; modal: true; padding: 24; width: Math.min(440, f.width - 40)
        background: Rectangle { radius: 4; color: f.c.surfaceContainerHigh; border.width: 2; border.color: f.c.primary }
        contentItem: ColumnLayout {
            spacing: 12
            Titre { text: "Playlists"; font.pixelSize: 22; color: f.c.primary; Layout.fillWidth: true }
            Text { text: (rangement.d.titre || "") + "  ·  " + (rangement.d.artiste || ""); textFormat: Text.PlainText; font.pixelSize: 14; color: f.c.onSurfaceVariant; elide: Text.ElideRight; Layout.fillWidth: true }
            ListView {
                id: lpl
                Layout.fillWidth: true; Layout.preferredHeight: Math.min(contentHeight, Math.max(88, f.height - 330)); clip: true; spacing: 2
                model: hibiki.playlists
                ScrollBar.vertical: Defilement { id: brg }
                delegate: AbstractButton {
                    id: cp
                    required property var modelData
                    readonly property bool dedans: rangement.dedans.indexOf(modelData.id) >= 0
                    width: ListView.view.width - (brg.size < 1 ? 18 : 0); implicitHeight: 44; hoverEnabled: true; focusPolicy: Qt.TabFocus
                    text: modelData.nom; Accessible.role: Accessible.CheckBox; Accessible.checked: dedans
                    onClicked: rangement.basculer(modelData.id, !dedans)
                    background: Biais { color: cp.dedans ? f.c.primary : f.c.onSurface; opacity: cp.dedans ? 0.18 : cp.hovered || cp.visualFocus ? 0.09 : 0 }
                    contentItem: RowLayout {
                        spacing: 12
                        Icone { text: cp.dedans ? "check_box" : "check_box_outline_blank"; color: cp.dedans ? f.c.primary : f.c.outline; Layout.leftMargin: 12 }
                        Text { text: cp.text; textFormat: Text.PlainText; font.pixelSize: 15; font.weight: cp.dedans ? Font.DemiBold : Font.Normal; color: f.c.onSurface; elide: Text.ElideRight; Layout.fillWidth: true }
                        Text { text: cp.modelData.nb; font.pixelSize: 12; color: f.c.onSurfaceVariant; Layout.rightMargin: 14 }
                    }
                }
            }
            RowLayout {
                spacing: 10; Layout.topMargin: 4
                Champ { id: nouvelle; icone: "add"; placeholderText: "Nouvelle playlist"; Layout.fillWidth: true; onAccepted: rangement.creer() }
                BoutonTexte { text: "Créer"; enabled: nouvelle.text.trim() !== ""; onClicked: rangement.creer() }
            }
            BoutonTexte { text: "Terminé"; plein: true; Layout.alignment: Qt.AlignRight; Layout.topMargin: 4; onClicked: rangement.close() }
        }
    }

    Dialog { // remplir une playlist avec des morceaux de la bibliothèque
        id: remplir
        property var pl: ({})
        property var tout: []
        property var dedans: []
        readonly property var liste: {
            const mots = quoi.text.toLowerCase().split(/\s+/).filter(x => x)
            return tout.filter(m => { const t = (m.titre + " " + m.artiste + " " + m.album).toLowerCase(); return mots.every(x => t.includes(x)) })
        }
        function ouvrir(p) { pl = p; quoi.clear(); dedans = hibiki.chansonsDe(p.id); tout = hibiki.toutesLesChansons(); open(); quoi.forceActiveFocus() }
        function basculer(id) { hibiki.classer(id, pl.id, dedans.indexOf(id) < 0); dedans = hibiki.chansonsDe(pl.id) }
        onClosed: tout = []
        anchors.centerIn: Overlay.overlay; modal: true; padding: 24; width: Math.min(600, f.width - 40); height: Math.min(680, f.height - 40)
        background: Rectangle { radius: 4; color: f.c.surfaceContainerHigh; border.width: 2; border.color: f.c.primary }
        contentItem: ColumnLayout {
            spacing: 12
            Titre { text: "Ajouter à " + (remplir.pl.nom || ""); font.pixelSize: 22; color: f.c.primary; Layout.fillWidth: true }
            Champ { id: quoi; Layout.fillWidth: true; placeholderText: "Chercher dans ma musique" }
            ListView {
                id: lch
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: remplir.liste
                ScrollBar.vertical: Defilement { id: bch }
                delegate: Rangee {
                    id: rch
                    required property var modelData
                    readonly property bool dedans: remplir.dedans.indexOf(modelData.id) >= 0
                    width: ListView.view.width - (bch.size < 1 ? 18 : 0); image: modelData.image; titre: modelData.titre; sous: modelData.artiste
                    active: dedans; onChoisi: remplir.basculer(modelData.id)
                    Bouton { icone: rch.dedans ? "check_circle" : "add_circle"; teinte: rch.dedans ? f.c.primary : f.c.onSurfaceVariant
                             aide: rch.dedans ? "Retirer de la playlist" : "Ajouter à la playlist"; onClicked: remplir.basculer(rch.modelData.id) }
                }
                Vide { anchors.centerIn: parent; visible: lch.count === 0; icone: "search_off"; titre: "Aucun morceau ne correspond"; texte: "Essaie un autre mot, ou télécharge-le dans « Trouver »." }
            }
            RowLayout {
                Text { text: remplir.dedans.length + (remplir.dedans.length > 1 ? " morceaux" : " morceau") + " dans la playlist"; font.pixelSize: 13; color: f.c.onSurfaceVariant; Layout.fillWidth: true }
                BoutonTexte { text: "Terminé"; plein: true; onClicked: remplir.close() }
            }
        }
    }

    Dialog { // importer : des fichiers choisis, ou les chansons déjà sur le PC
        id: importation
        anchors.centerIn: Overlay.overlay; modal: true; padding: 24; width: Math.min(620, f.width - 40); height: douteux.count ? Math.min(680, f.height - 40) : implicitHeight
        background: Rectangle { radius: 4; color: f.c.surfaceContainerHigh; border.width: 2; border.color: f.c.primary }
        contentItem: ColumnLayout {
            spacing: 12
            Titre { text: "Importer"; font.pixelSize: 22; color: f.c.primary; Layout.fillWidth: true }
            Flow {
                Layout.fillWidth: true; spacing: 8
                BoutonTexte { text: "Choisir des fichiers"; icone: "upload_file"; onClicked: { importation.close(); choixFichiers.open() } }
                BoutonTexte { text: hibiki.pcCherche ? "Recherche en cours…" : "Chercher sur le PC"; icone: "computer"; enabled: !hibiki.pcCherche; onClicked: hibiki.chercherSurPc() }
            }
            AbstractButton {
                id: seul
                Layout.fillWidth: true; hoverEnabled: true; focusPolicy: Qt.TabFocus; padding: 8; text: "Importer tout seul"; onClicked: hibiki.basculerPc()
                background: Biais { color: f.c.onSurface; opacity: seul.hovered || seul.visualFocus ? 0.09 : 0 }
                contentItem: RowLayout {
                    spacing: 12
                    Icone { text: hibiki.pcSeul ? "check_box" : "check_box_outline_blank"; color: f.c.primary }
                    ColumnLayout {
                        spacing: 2
                        Text { text: seul.text; font.pixelSize: 15; font.weight: Font.DemiBold; color: f.c.onSurface }
                        Text { text: "Hibiki ajoute les nouvelles chansons du PC. Tes fichiers ne sont pas déplacés."; font.pixelSize: 12; color: f.c.onSurfaceVariant; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    }
                }
            }
            Titre { visible: douteux.count > 0; text: "À vérifier  ·  " + douteux.count; font.pixelSize: 17; color: f.c.primary; Layout.topMargin: 4 }
            ListView {
                id: douteux
                visible: count > 0; Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: importation.visible ? hibiki.pcDouteux : []
                property real y0: 0
                onModelChanged: contentY = Math.min(y0, Math.max(0, contentHeight - height))
                ScrollBar.vertical: Defilement { id: bdt }
                delegate: Rangee {
                    id: rdt
                    required property var modelData
                    width: ListView.view.width - (bdt.size < 1 ? 18 : 0); image: ""; titre: modelData.titre; duree: modelData.duree
                    sous: modelData.artiste + "  ·  " + modelData.chemin.split("/").slice(-2, -1)[0]
                    onChoisi: { douteux.y0 = douteux.contentY; hibiki.trancher(modelData.chemin, true) }
                    Bouton { icone: "close"; teinte: f.c.onSurfaceVariant; aide: "Ne plus proposer"; onClicked: { douteux.y0 = douteux.contentY; hibiki.trancher(rdt.modelData.chemin, false) } }
                    Bouton { icone: "add_circle"; teinte: f.c.primary; aide: "Importer"; onClicked: { douteux.y0 = douteux.contentY; hibiki.trancher(rdt.modelData.chemin, true) } }
                }
            }
            BoutonTexte { text: "Terminé"; plein: true; Layout.alignment: Qt.AlignRight; onClicked: importation.close() }
        }
    }

    Dialog {
        id: confirmer
        property var d: ({})
        anchors.centerIn: Overlay.overlay; modal: true; padding: 24; width: Math.min(420, f.width - 40)
        background: Rectangle { radius: 4; color: f.c.surfaceContainerHigh; border.width: 2; border.color: f.c.primary }
        contentItem: ColumnLayout {
            spacing: 12
            Text { text: "Supprimer « " + (confirmer.d.titre || "") + " » ?"; textFormat: Text.PlainText; font.pixelSize: 18; font.weight: Font.DemiBold; color: f.c.onSurface; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Text { text: "Le fichier ira à la corbeille."; font.pixelSize: 14; color: f.c.onSurfaceVariant }
            RowLayout {
                Layout.topMargin: 8; Layout.alignment: Qt.AlignRight; spacing: 8
                BoutonTexte { text: "Garder"; onClicked: confirmer.close() }
                BoutonTexte { text: "Supprimer"; plein: true; onClicked: { hibiki.supprimer(confirmer.d.id); confirmer.close() } }
            }
        }
    }

    Rectangle {
        id: avis
        function dire(t) { texte.text = t; opacity = 1; minuterie.restart() }
        z: 10; opacity: 0; visible: opacity > 0; radius: 4; color: f.c.inverseSurface
        width: Math.min(texte.implicitWidth + 36, f.width - 40); height: texte.height + 20
        anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 92 - height - 18
        Behavior on opacity { NumberAnimation { duration: 180 } }
        Text { id: texte; anchors.centerIn: parent; width: Math.min(implicitWidth, f.width - 76); wrapMode: Text.Wrap; textFormat: Text.PlainText; font.pixelSize: 14; color: f.c.surface }
        Timer { id: minuterie; interval: 4500; onTriggered: avis.opacity = 0 }
    }
}
