import QtQuick
import "."

Image {
    property string name
    property color color: Theme.paper
    property real size: 20

    width: size
    height: size
    sourceSize: Qt.size(size, size)
    source: name ? "image://icon/" + name + "/" + String(color).slice(-6) : ""
}
