import QtQuick
import "."

// The song that's playing, in a list.
Row {
    id: bars
    property bool playing: false
    spacing: 2
    height: 16

    Repeater {
        model: [420, 560, 340]
        Rectangle {
            id: bar
            required property int modelData
            required property int index
            width: 3
            height: [9, 15, 6][index]
            radius: 1.5
            color: Theme.amber
            anchors.bottom: parent.bottom
            SequentialAnimation on height {
                running: bars.playing
                loops: Animation.Infinite
                NumberAnimation { to: 16; duration: bar.modelData; easing.type: Easing.InOutSine }
                NumberAnimation { to: 4; duration: bar.modelData; easing.type: Easing.InOutSine }
            }
        }
    }
}
