import QtQuick
import "."

IconButton {
    property bool liked: false

    name: liked ? "heartFill" : "heart"
    color: liked ? Theme.amber : Theme.haze
    tip: liked ? "Unlike" : "Like"
}
