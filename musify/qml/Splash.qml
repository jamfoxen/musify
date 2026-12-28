import QtQuick
import "."

// Startup: the queue ribbon assembles, the needle sweeps across lighting it up, and the
// wordmark settles in above. Then the app takes over.
Item {
    id: splash
    property real sweep: 0
    property real grow: 0
    property bool played: false

    readonly property var lengths: [252, 185, 321, 214, 176, 240, 198]
    readonly property real strip: Math.max(260, Math.min(520, width * 0.5))

    DragArea { anchors.fill: parent }
    ParallelAnimation {
        running: true
        NumberAnimation { target: splash; property: "grow"; to: 1; duration: 600; easing.type: Easing.OutCubic }
        SequentialAnimation {
            PauseAnimation { duration: 300 }
            NumberAnimation { target: splash; property: "sweep"; to: 1; duration: 750; easing.type: Easing.InOutCubic }
        }
        onFinished: splash.played = true
    }
    states: State {
        name: "gone"
        when: splash.played && !app.loading
        PropertyChanges { splash.opacity: 0; splash.visible: false }
    }
    transitions: Transition {
        to: "gone"
        SequentialAnimation {
            NumberAnimation { property: "opacity"; duration: 320; easing.type: Easing.OutCubic }
            PropertyAction { property: "visible" }
        }
    }

    Row {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: ribbon.top; bottomMargin: 30 }
        opacity: splash.grow
        spacing: 12
        Rectangle {
            width: 38; height: 38; radius: 19; color: Theme.amber
            anchors.verticalCenter: parent.verticalCenter
            Rectangle { anchors.centerIn: parent; width: 13; height: 13; radius: 6.5; color: Theme.ink }
        }
        Label { text: "musify"; font.family: Theme.display; font.weight: Font.DemiBold; font.pixelSize: 46 }
    }
    Item {
        id: ribbon
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 40
        width: splash.strip
        height: 20
        Row {
            spacing: 3
            Repeater {
                model: splash.lengths
                Item {
                    id: seg
                    required property int modelData
                    required property int index
                    width: (splash.strip - 18) * modelData / 1586
                    height: 20
                    Rectangle { width: parent.width * splash.grow; height: 20; radius: 4; color: Theme.album[seg.index]; opacity: 0.3 }
                    Rectangle { width: Math.max(0, Math.min(seg.width, splash.strip * splash.sweep - seg.x)); height: 20; radius: Math.min(4, width / 2); color: Theme.album[seg.index] }
                }
            }
        }
        Rectangle { x: parent.width * splash.sweep - 1.5; y: -7; width: 3; height: 34; radius: 1.5; color: Theme.amber; opacity: splash.grow }
        Rectangle { x: parent.width * splash.sweep - 6; y: -14; width: 12; height: 12; radius: 6; color: Theme.amber; opacity: splash.grow }
    }
    Label {
        anchors { horizontalCenter: parent.horizontalCenter; top: ribbon.bottom; topMargin: 26 }
        visible: splash.played && app.loading
        text: "Reading your music…"
        color: Theme.haze
        font.pixelSize: 13
    }
}
