import QtQuick
import QtQuick.Controls.Basic
import "."

ToolTip {
    id: tip
    delay: 500
    padding: 8
    margins: 16  // in line with the panels
    contentItem: Label { text: tip.text; font.pixelSize: 13 }
    background: Rectangle { color: Theme.solid; radius: 9; border.color: Theme.line }
}
