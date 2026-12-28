import QtQuick

// Stand-ins for things on their way, in the place the real ones will take. They breathe together.
Column {
    id: skeleton
    property string waitingFor  // for screen readers
    Accessible.role: Accessible.StaticText
    Accessible.name: "Loading " + waitingFor
    SequentialAnimation on opacity {
        running: skeleton.visible
        loops: Animation.Infinite
        NumberAnimation { to: 0.45; duration: 750; easing.type: Easing.InOutSine }
        NumberAnimation { to: 1; duration: 750; easing.type: Easing.InOutSine }
    }
}
