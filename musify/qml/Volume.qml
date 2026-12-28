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
            height: 6
            radius: 3
            color: Theme.track
            Rectangle { width: slider.visualPosition * parent.width; height: 6; radius: 3; color: Theme.paper }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: (slider.height - height) / 2
            width: 16; height: 16; radius: 8
            color: Theme.paper
            border { width: slider.visualFocus ? 3 : 0; color: Theme.amber }
        }
        WheelHandler { onWheel: event => app.setVolume(Math.max(0, Math.min(1, app.volume + Math.sign(event.angleDelta.y) * 0.05))) }
    }
}
