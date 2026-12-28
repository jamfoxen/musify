import QtQuick
import "."

IconButton {
    id: control
    property bool playing: false
    property bool loading: false

    side: 44
    size: side * 0.44
    name: loading ? "" : playing ? "pause" : "play"
    tip: playing ? "Pause" : "Play"
    color: Theme.amberInk
    fill: Theme.amber

    Spinner {
        anchors.centerIn: parent
        size: control.side * 0.46
        visible: control.loading
        color: Theme.amberInk
    }
}
