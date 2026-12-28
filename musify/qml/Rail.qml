import QtQuick
import QtQuick.Controls.Basic
import "."

// Left side: the wordmark, the two main pages and your shelf of playlists and albums.
Item {
    id: rail
    property bool compact: false
    width: compact ? 68 : 252

    Glass { anchors.fill: parent; tint: Theme.veil; place: rail.height }

    component Entry: AbstractButton {
        id: entry
        property bool selected: false
        property string label
        property string detail
        property string iconName
        property var cover: null

        width: parent.width
        height: cover ? 52 : 40
        focusPolicy: Qt.TabFocus
        Accessible.name: label
        Keys.onReturnPressed: clicked()
        background: Rectangle {
            radius: 14  // the panel's 22 minus its 8 px gap
            color: entry.selected ? Theme.lit : entry.hovered ? Theme.soft : "transparent"
            border.width: entry.visualFocus ? 2 : 0
            border.color: Theme.amber
        }
        contentItem: Item {
            Icon {
                visible: entry.iconName
                name: entry.iconName
                size: 20
                x: rail.compact ? (parent.width - size) / 2 : 14
                anchors.verticalCenter: parent.verticalCenter
                color: entry.selected ? Theme.paper : Theme.haze
            }
            Loader {
                active: entry.cover !== null
                x: rail.compact ? (parent.width - 40) / 2 : 6
                anchors.verticalCenter: parent.verticalCenter
                sourceComponent: Cover { side: 40; art: entry.cover.art; seed: entry.cover.seed }
            }
            Column {
                visible: !rail.compact
                x: entry.cover ? 58 : 46
                width: parent.width - x - 8
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1
                Label { width: parent.width; text: entry.label; font.weight: entry.selected ? Font.DemiBold : Font.Medium; color: entry.selected || entry.cover ? Theme.paper : Theme.haze }
                Label { width: parent.width; visible: entry.detail; text: entry.detail; color: Theme.haze; font.pixelSize: 12 }
            }
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        Tip { x: entry.width + 6; y: (entry.height - height) / 2; visible: rail.compact && entry.hovered; text: entry.detail ? entry.label + "\n" + entry.detail : entry.label }
    }

    function isOpen(kind, id) { return app.page.kind === kind && (kind !== "collection" || app.page.id === id) }

    Item {
        id: mark
        width: parent.width
        height: 62
        DragArea { anchors.fill: parent }
        Row {
            x: rail.compact ? (rail.width - 24) / 2 : 22
            anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            Rectangle {
                width: 24; height: 24; radius: 12; color: Theme.amber
                anchors.verticalCenter: parent.verticalCenter
                Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: Theme.ink }
            }
            Label { visible: !rail.compact; text: "musify"; font.family: Theme.display; font.weight: Font.DemiBold; font.pixelSize: 24 }
        }
    }
    Column {
        id: nav
        anchors.top: mark.bottom
        x: 8
        width: parent.width - 16
        spacing: 2
        Entry { label: "Home"; iconName: "home"; selected: rail.isOpen("home"); onClicked: app.open("home") }
        Entry { label: "All songs"; iconName: "library"; selected: rail.isOpen("songs"); onClicked: app.open("songs") }
        // Musify's own likes are for files; YouTube's have their own playlist below.
        Entry { visible: app.localAlbums.length > 0; label: "Liked songs"; iconName: "heart"; selected: rail.isOpen("liked"); onClicked: app.open("liked") }
    }
    Flickable {
        anchors { top: nav.bottom; topMargin: 14; bottom: parent.bottom; bottomMargin: 8 }
        x: 8
        width: parent.width - 8
        contentHeight: shelf.height + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Bar {}

        Column {
            id: shelf
            width: parent.width - 8
            spacing: 2

            YouTubeStatus {
                visible: !rail.compact && !["ready", "loading"].includes(state_) && app.page.kind !== "home"
                x: 14
                width: parent.width - 22
                bottomPadding: 14
            }
            Skeleton {
                visible: app.youtube.state === "loading" && !app.shelf.some(c => c.group === "YouTube Music")
                width: parent.width
                spacing: 2
                waitingFor: "your playlists"
                Item { visible: !rail.compact; width: 1; height: 34; Ghost { x: 14; y: 12; width: 88; height: 11 } }
                Repeater {
                    model: 6
                    Item {
                        id: ghost
                        required property int index
                        width: shelf.width
                        height: 52
                        Ghost { x: rail.compact ? (parent.width - 40) / 2 : 6; y: 6; width: 40; height: 40 }
                        Ghost { visible: !rail.compact; x: 58; y: 12; width: [120, 90, 140][ghost.index % 3]; height: 11 }
                        Ghost { visible: !rail.compact; x: 58; y: 31; width: [60, 75, 50][ghost.index % 3]; height: 9 }
                    }
                }
            }
            Repeater {
                model: app.shelf
                Column {
                    id: slot
                    required property var modelData
                    required property int index
                    width: shelf.width
                    Label {
                        visible: !rail.compact && (slot.index === 0 || app.shelf[slot.index - 1].group !== slot.modelData.group)
                        text: slot.modelData.group
                        leftPadding: 14
                        height: 34
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        color: Theme.haze
                    }
                    Entry {
                        label: slot.modelData.title
                        detail: slot.modelData.detail
                        cover: slot.modelData
                        selected: rail.isOpen("collection", slot.modelData.id)
                        onClicked: app.open("collection", slot.modelData.id)
                    }
                }
            }
        }
    }
}
