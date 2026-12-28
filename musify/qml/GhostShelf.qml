import QtQuick
import "."

// A Shelf that hasn't arrived yet.
Skeleton {
    id: shelf
    property real side: 168
    spacing: 14
    clip: true
    Item { width: 1; height: 34; Ghost { width: 190; height: 18; anchors.verticalCenter: parent.verticalCenter } }
    Row {
        spacing: 20
        height: shelf.side + 52
        Repeater {
            model: Math.max(0, Math.ceil(shelf.width / (shelf.side + 20)))
            Item {
                width: shelf.side
                height: shelf.side + 52
                Ghost { width: shelf.side; height: width; radius: 12 }
                Ghost { y: shelf.side + 14; width: shelf.side * 0.75; height: 12 }
                Ghost { y: shelf.side + 34; width: shelf.side * 0.5; height: 10 }
            }
        }
    }
}
