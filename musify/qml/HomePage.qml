import QtQuick
import QtQuick.Controls.Basic
import "."

Flickable {
    id: home
    readonly property real pad: 24
    readonly property var shelves: app.homeShelves
    readonly property var albums: app.localAlbums
    readonly property int columns: Math.max(2, Math.floor((page.width + 20) / 280))

    contentHeight: page.y + page.height + window.bottomInset
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    ScrollBar.vertical: Bar { topPadding: window.topInset; bottomPadding: window.bottomInset }

    Column {
        id: page
        x: home.pad
        y: window.topInset + 8
        width: home.width - home.pad * 2
        spacing: 34

        Column {
            visible: !home.shelves.length && !["ready", "loading"].includes(app.youtube.state)
            width: Math.min(parent.width, 520)
            spacing: 14
            Label { text: "Bring in your music"; font.family: Theme.display; font.weight: Font.Bold; font.pixelSize: 38 }
            YouTubeStatus { width: parent.width; large: true }
        }
        Column {
            visible: !home.shelves.length && app.youtube.state === "loading"
            width: parent.width
            spacing: 34
            Skeleton {
                width: parent.width
                spacing: 16
                waitingFor: "your library"
                Item { width: 1; height: 46; Ghost { width: 240; height: 28; radius: 9; anchors.verticalCenter: parent.verticalCenter } }
                Grid {
                    columns: home.columns
                    spacing: 10
                    Repeater {
                        model: home.columns * 3
                        Rectangle {
                            width: (page.width - 10 * (home.columns - 1)) / home.columns
                            height: 64
                            radius: 14
                            color: Theme.alpha(Theme.paper, 0.07)
                            Ghost { x: 7; y: 7; width: 50; height: 50 }
                            Ghost { x: 69; y: 18; width: (parent.width - 81) * 0.7; height: 12 }
                            Ghost { x: 69; y: 38; width: (parent.width - 81) * 0.45; height: 10 }
                        }
                    }
                }
            }
            GhostShelf { width: parent.width; waitingFor: "more music" }
        }
        // The first shelf ("Listen again") is what you came for: everything in reach, no scrolling.
        Column {
            visible: home.shelves.length > 0
            width: parent.width
            spacing: 16
            Label {
                width: parent.width
                text: home.shelves.length ? home.shelves[0].title : ""
                font.family: Theme.display
                font.weight: Font.Bold
                font.pixelSize: 38
            }
            Grid {
                width: parent.width
                columns: home.columns
                spacing: 10
                Repeater {
                    model: home.shelves.length ? home.shelves[0].tiles.slice(0, home.columns * 3) : []
                    Tile {
                        required property var modelData
                        item: modelData
                        wide: true
                        width: (page.width - 10 * (home.columns - 1)) / home.columns
                    }
                }
            }
        }
        Repeater {
            model: home.shelves.slice(1)
            Shelf { required property var modelData; width: page.width; title: modelData.title; tiles: modelData.tiles }
        }
        Column {
            visible: home.albums.length > 0
            width: parent.width
            spacing: 16
            Label { text: "On this computer"; font.family: Theme.display; font.weight: Font.DemiBold; font.pixelSize: 24 }
            Grid {
                id: grid
                readonly property int across: Math.max(2, Math.floor((width + 20) / 196))
                width: parent.width
                columns: across
                columnSpacing: 20
                rowSpacing: 24
                Repeater {
                    model: home.albums
                    Tile { required property var modelData; item: modelData; side: Math.floor((grid.width - 20 * (grid.across - 1)) / grid.across) }
                }
            }
        }
    }
}
