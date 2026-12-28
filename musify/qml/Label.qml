import QtQuick
import "."

// One line of interface text, cut with an ellipsis when it doesn't fit.
Text {
    color: Theme.paper
    font.family: Theme.body
    font.pixelSize: 14
    elide: Text.ElideRight
    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
}
