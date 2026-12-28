import QtQuick
import QtQuick.Controls.Basic
import "."

Row {
    property bool slim: false
    spacing: 4
    IconButton {
        anchors.verticalCenter: parent.verticalCenter
        name: app.volume > 0 ? "volume" : "mute"
        tip: app.silent ? "No sound device: playing silently" : app.volume > 0 ? "Mute" : "Unmute"
        color: app.silent ? Theme.rose : Theme.haze
        onClicked: app.toggleMute()
    }
    Slider {
        id: slider
        readonly property bool awake: hovered || pressed || visualFocus
        visible: !parent.slim
        anchors.verticalCenter: parent.verticalCenter
        width: 96
        height: 24
        focusPolicy: Qt.TabFocus
        Accessible.name: "Volume"
        value: app.volume
        onMoved: app.setVolume(value)
        background: Rectangle {
            x: slider.leftPadding
            y: (slider.height - height) / 2
            width: slider.availableWidth
            height: slider.awake ? 6 : 4
            radius: height / 2
            color: Theme.track
            Behavior on height { NumberAnimation { duration: 140 } }
            Rectangle { width: slider.visualPosition * parent.width; height: parent.height; radius: height / 2; color: Theme.paper }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: (slider.height - height) / 2
            width: 14; height: 14; radius: 7
            scale: slider.awake ? 1 : 0
            Behavior on scale { NumberAnimation { duration: 140 } }
            color: Theme.paper
            border { width: slider.visualFocus ? 3 : 0; color: Theme.amber }
        }
        WheelHandler { onWheel: event => app.setVolume(Math.max(0, Math.min(1, app.volume + Math.sign(event.angleDelta.y) * 0.05))) }
    }
}
