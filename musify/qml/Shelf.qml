import QtQuick
import "."

// A titled row of tiles that scrolls sideways.
Column {
    id: shelf
    property string title
    property var tiles: []
    property real side: 168
    property real titleSize: 24
    spacing: 14

    Item {
        width: parent.width
        height: 34
        Label {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - 90
            text: shelf.title
            font.family: Theme.display
            font.weight: Font.DemiBold
            font.pixelSize: shelf.titleSize
        }
        Row {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            visible: list.contentWidth > list.width
            IconButton { name: "left"; tip: "Back"; color: Theme.paper; enabled: !list.atXBeginning; onClicked: list.page(-1) }
            IconButton { name: "right"; tip: "More"; color: Theme.paper; enabled: !list.atXEnd; onClicked: list.page(1) }
        }
    }
    ListView {
        id: list
        width: parent.width
        height: shelf.side + 52
        orientation: ListView.Horizontal
        spacing: 20
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: shelf.tiles
        delegate: Tile { required property var modelData; item: modelData; side: shelf.side }

        function page(way) {
            slide.to = Math.max(0, Math.min(contentWidth - width, contentX + way * (width - shelf.side)))
            slide.restart()
        }
        NumberAnimation { id: slide; target: list; property: "contentX"; duration: 320; easing.type: Easing.OutCubic }
    }
}
