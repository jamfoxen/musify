import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import "."

// A list of songs under its heading: a collection, all songs, likes or search results.
ListView {
    id: list
    readonly property real pad: 24
    readonly property var info: app.heading
    readonly property bool collection: app.page.kind === "collection"
    readonly property bool searching: app.page.kind === "search"
    readonly property bool showAlbum: !info.album && width > 700
    readonly property bool ours: { app.song; return app.isQueueFrom(app.page.kind, app.page.id) }

    readonly property bool waiting: !info.loaded && !app.notice  // the songs are on their way
    readonly property bool looking: searching && app.searching
    readonly property bool ghosts: waiting || looking

    model: app.tracks
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    bottomMargin: window.bottomInset
    reuseItems: true
    ScrollBar.vertical: Bar { topPadding: window.topInset; bottomPadding: window.bottomInset }

    // The heading grows when search results arrive: stay at its top until you scroll.
    property bool atTop: true
    onMovementEnded: atTop = atYBeginning
    onOriginYChanged: if (atTop) positionViewAtBeginning()
    Connections {
        target: app
        function onPageChanged() { list.atTop = true }
    }

    header: Column {
        x: list.pad
        width: list.width - list.pad * 2
        spacing: 22
        topPadding: window.topInset + 8
        bottomPadding: 14

        Flow {
            width: parent.width
            spacing: 28
            Item {
                id: art
                visible: list.collection
                width: 208
                height: 208
                RectangularShadow { anchors.fill: parent; radius: 12; offset.y: 14; blur: 40; color: Qt.rgba(0, 0, 0, 0.45) }
                Cover { side: 208; art: list.info.art || ""; seed: list.info.seed || 0 }
            }
            Item {
                readonly property bool beside: list.collection && parent.width > 560
                width: beside ? parent.width - 236 : parent.width
                height: beside ? Math.max(208, words.height) : words.height
                Column {
                    id: words
                    anchors.bottom: parent.bottom
                    width: parent.width
                    spacing: 10
                    Text {
                        width: parent.width
                        text: list.info.title
                        textFormat: Text.PlainText
                        color: Theme.paper
                        wrapMode: Text.Wrap
                        maximumLineCount: 3
                        elide: Text.ElideRight
                        font.family: Theme.display
                        font.weight: list.collection ? Font.ExtraBold : Font.Bold
                        // Short names go big; long playlist titles stay readable.
                        font.pixelSize: !list.collection ? 38 : text.length < 14 ? 72 : text.length < 32 ? 52 : 38
                        lineHeight: 0.98
                    }
                    Label { visible: text; width: parent.width; text: list.info.byline || ""; font.weight: Font.DemiBold }
                    Label { visible: text; width: parent.width; text: list.info.summary; color: Theme.haze }
                    Skeleton {
                        visible: list.ghosts && !list.info.summary
                        waitingFor: "details"
                        topPadding: 3
                        bottomPadding: 3
                        Ghost { width: 150; height: 12 }
                    }
                }
            }
        }
        Label {
            visible: list.searching && !app.searching && (app.searchError || ["off", "failed"].includes(app.youtube.state))
            width: parent.width
            text: app.searchError || "Connect YouTube Music to search all of it, not only your library."
            color: app.searchError ? Theme.rose : Theme.haze
        }
        GhostShelf { visible: list.looking; width: parent.width; side: 144; waitingFor: "albums and playlists" }
        Shelf {
            visible: list.searching && !app.searching && app.foundCollections.length > 0
            width: parent.width
            title: "Albums and playlists"
            titleSize: 20
            side: 144
            tiles: list.searching ? app.foundCollections : []
        }
        Row {
            visible: list.count > 0 || list.ghosts || !list.info.loaded
            enabled: list.count > 0 || !list.info.loaded
            spacing: 12
            PlayButton {
                side: 52
                playing: list.ours && app.playing
                onClicked: list.ours ? app.togglePlay() : app.playRow(0)
            }
            IconButton { anchors.verticalCenter: parent.verticalCenter; side: 40; size: 21; name: "shuffle"; tip: "Shuffle"; color: Theme.amber; onClicked: app.shufflePage() }
        }
        Label {
            visible: list.count === 0 && text
            width: parent.width
            wrapMode: Text.Wrap
            color: Theme.haze
            text: !list.info.loaded ? app.notice
                : list.collection ? "No songs in here."
                : list.searching ? (app.searching || app.searchError ? "" : "Nothing matches. Try part of a song title, artist or album name.")
                : app.page.kind === "liked" ? "Songs you like show up here. Click the heart next to any song to add it."
                : "No songs yet. Put music in your Music folder, or connect YouTube Music from Home."
        }
    }

    // Empty rows in the shape of the real ones, which take their place.
    footer: Skeleton {
        width: list.width
        visible: list.ghosts
        height: visible ? implicitHeight : 0
        waitingFor: "songs"
        Repeater {
            model: list.ghosts ? 10 : 0
            Item {
                id: ghost
                required property int index
                readonly property real start: list.info.album ? 64 : 118
                width: list.width
                height: 54
                Ghost { x: 32; y: 21; width: 12; height: 12 }
                Ghost { visible: !list.info.album; x: 64; y: 7; width: 40; height: 40 }
                Ghost { x: ghost.start; y: 12; width: [190, 130, 230, 160, 110][ghost.index % 5]; height: 12 }
                Ghost { x: ghost.start; y: 32; width: [90, 120, 80, 105, 70][ghost.index % 5]; height: 10 }
                Ghost { x: parent.width - 62; y: 21; width: 32; height: 12 }
            }
        }
    }

    delegate: AbstractButton {
        id: row
        required property int index
        required property int track
        required property string title
        required property string artist
        required property string album
        required property string length
        required property string art
        required property int seed
        required property bool liked
        readonly property bool current: app.song.track === track

        width: list.width
        leftInset: 12
        rightInset: 16
        leftPadding: 12
        rightPadding: 16
        height: 54
        focusPolicy: Qt.TabFocus
        Accessible.name: title + ", " + artist
        Keys.onReturnPressed: clicked()
        onClicked: current ? app.togglePlay() : app.playRow(index)

        background: Rectangle {
            radius: 12
            color: row.current ? Theme.hover : row.hovered ? Theme.soft : "transparent"
            border.width: row.visualFocus ? 2 : 0
            border.color: Theme.amber
        }
        contentItem: Item {
            Item {
                id: lead
                x: 12
                width: 28
                height: parent.height
                Label { anchors.centerIn: parent; visible: !row.hovered && !row.current; text: row.index + 1; color: Theme.haze; font.features: { "tnum": 1 } }
                Icon { anchors.centerIn: parent; visible: row.hovered; name: row.current && app.playing ? "pause" : "play"; size: 17 }
                EqBars { anchors.centerIn: parent; visible: row.current && !row.hovered; playing: visible && app.playing }
            }
            Loader {
                id: thumb
                active: !list.info.album
                x: 52
                width: active ? 40 : 0
                anchors.verticalCenter: parent.verticalCenter
                sourceComponent: Cover { side: 40; art: row.art; seed: row.seed }
            }
            Column {
                id: name
                x: thumb.active ? 106 : 52
                width: (list.showAlbum ? parent.width * 0.55 : heart.x - 12) - x
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1
                Label { width: parent.width; text: row.title; font.pixelSize: 15; font.weight: Font.Medium; color: row.current ? Theme.amber : Theme.paper }
                Label { width: parent.width; text: row.artist; font.pixelSize: 13; color: Theme.haze }
            }
            Label {
                visible: list.showAlbum
                x: parent.width * 0.55 + 16
                width: heart.x - x - 12
                anchors.verticalCenter: parent.verticalCenter
                text: row.album
                color: Theme.haze
            }
            HeartButton {
                id: heart
                anchors.verticalCenter: parent.verticalCenter
                x: parent.width - 104
                size: 16
                liked: row.liked
                opacity: row.liked || row.hovered || visualFocus ? 1 : 0
                onClicked: app.toggleLike(row.track)
            }
            Label {
                anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
                text: row.length
                color: Theme.haze
                font.features: { "tnum": 1 }
            }
        }
    }
}
