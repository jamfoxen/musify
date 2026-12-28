import QtQuick
import QtQuick.Controls.Basic
import "."

ScrollBar {
    id: bar
    width: 10
    padding: 3
    contentItem: Rectangle {
        radius: 2
        color: Theme.paper
        opacity: bar.size >= 1 ? 0 : bar.pressed ? 0.5 : bar.hovered ? 0.35 : 0.16
    }
}
