import QtQuick
import QtQuick.Controls.Basic
import "."

// A button with just an icon. `tip` names it, on hover and for screen readers.
AbstractButton {
    id: control
    property string name
    property string tip
    property real size: 18
    property real side: 34
    property bool lit: false
    property bool onBar: false  // sits in one of the small panels at the top of the window
    property color color: Theme.haze
    property color fill: "transparent"

    implicitWidth: side
    implicitHeight: side
    opacity: enabled ? 1 : 0.4
    scale: down ? 0.93 : 1
    Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutQuad } }
    activeFocusOnTab: true
    focusPolicy: Qt.TabFocus
    Accessible.name: tip
    Keys.onReturnPressed: clicked()

    background: Rectangle {
        radius: control.onBar ? 16 : control.side * 0.32  // the panel's 21 minus its 5 px gap
        color: control.fill
        border.width: control.visualFocus ? 2 : 0
        border.color: control.fill.a ? Theme.paper : Theme.amber

        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: control.lit ? Theme.lit : Theme.hover
            opacity: control.lit || control.hovered ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 140 } }
        }
    }
    contentItem: Item {
        Icon { anchors.centerIn: parent; name: control.name; size: control.size; color: control.color }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    Tip { y: control.onBar ? control.height + 13 : -height - 6; visible: control.hovered && control.tip; text: control.tip }
}
