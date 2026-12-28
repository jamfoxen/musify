import QtQuick
import QtQuick.Controls.Basic
import "."

// A cover with its title: stacked on shelves, side by side when `wide`.
AbstractButton {
    id: tile
    required property var item
    property bool wide: false
    property real side: 168

    implicitWidth: side
    implicitHeight: wide ? 64 : side + 52
    focusPolicy: Qt.TabFocus
    Accessible.name: item.title
    Keys.onReturnPressed: clicked()
    onClicked: item.kind === "song" ? app.playSong(item.id) : app.open("collection", item.id)

    background: Rectangle {
        visible: tile.wide || tile.visualFocus
        radius: tile.wide ? 14 : 12
        color: !tile.wide ? "transparent" : tile.hovered ? Theme.lit : Theme.soft
        border.width: tile.visualFocus ? 2 : 0
        border.color: Theme.amber
    }
    contentItem: Item {
        Cover {
            id: cover
            x: tile.wide ? 7 : 0
            y: x
            side: tile.wide ? 50 : tile.side
            art: tile.item.art
            seed: tile.item.seed
            Rectangle {
                anchors.fill: parent
                radius: cover.radius
                color: Theme.paper
                opacity: tile.hovered && !tile.wide ? 0.1 : 0
                Behavior on opacity { NumberAnimation { duration: 120 } }
            }
        }
        Column {
            x: tile.wide ? 69 : 0
            y: tile.wide ? (64 - height) / 2 : tile.side + 10
            width: tile.width - x - (tile.wide ? 12 : 0)
            spacing: 2
            Label { width: parent.width; text: tile.item.title; font.weight: Font.Medium; font.pixelSize: 15 }
            Label { width: parent.width; text: tile.item.detail; color: Theme.haze; font.pixelSize: 13; visible: text }
        }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
