import QtQuick
import QtQuick.Controls.Basic
import "."

// A button with words on it: amber for the main action, quiet otherwise.
AbstractButton {
    id: control
    property string iconName
    property bool primary: false
    property bool busy: false
    property color ink: primary ? Theme.amberInk : Theme.paper

    implicitHeight: 34
    leftPadding: iconName || busy ? 11 : 16
    rightPadding: 16
    activeFocusOnTab: true
    focusPolicy: Qt.TabFocus
    Keys.onReturnPressed: clicked()

    background: Rectangle {
        radius: 11
        color: control.primary ? (control.hovered ? "#f7c267" : Theme.amber) : control.hovered ? Theme.lit : Theme.soft
        border.width: control.visualFocus ? 2 : 0
        border.color: control.primary ? Theme.paper : Theme.amber
    }
    contentItem: Row {
        spacing: 8
        Spinner { visible: control.busy; size: 14; color: control.ink; anchors.verticalCenter: parent.verticalCenter }
        Icon { visible: control.iconName && !control.busy; name: control.iconName; size: 16; color: control.ink; anchors.verticalCenter: parent.verticalCenter }
        Label {
            text: control.text
            color: control.ink
            font.pixelSize: 13
            font.weight: Font.DemiBold
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, 360)
        }
    }
    HoverHandler { cursorShape: control.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor }
}
