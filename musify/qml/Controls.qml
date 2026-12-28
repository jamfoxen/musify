import QtQuick
import "."

Row {
    id: controls
    property bool few: false  // only previous, play and next
    spacing: 6

    component Small: IconButton {
        side: 40
        size: 20
        anchors.verticalCenter: parent.verticalCenter
    }
    Small { visible: !controls.few; name: "shuffle"; tip: app.shuffle ? "Shuffle is on" : "Shuffle"; color: app.shuffle ? Theme.amber : Theme.paper; onClicked: app.toggleShuffle() }
    Small { name: "prev"; tip: "Previous"; color: Theme.paper; onClicked: app.previous() }
    PlayButton { side: 48; playing: app.playing; loading: app.waiting; onClicked: app.togglePlay() }
    Small { name: "next"; tip: "Next"; color: Theme.paper; onClicked: app.next() }
    Small {
        visible: !controls.few
        name: "repeat"
        tip: ["Repeat", "Repeating the queue", "Repeating this song"][app.repeat]
        color: app.repeat ? Theme.amber : Theme.paper
        onClicked: app.cycleRepeat()
        Rectangle {
            visible: app.repeat === 2
            anchors { right: parent.right; top: parent.top }
            width: 15; height: 15; radius: 7.5
            color: Theme.amber
            Label { anchors.centerIn: parent; text: "1"; font.pixelSize: 10; font.weight: Font.DemiBold; color: Theme.amberInk }
        }
    }
}
