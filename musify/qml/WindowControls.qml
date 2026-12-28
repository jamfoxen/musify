import QtQuick
import "."

// Minimize, maximize, close.
Item {
    width: 116
    height: 42
    component Cell: IconButton { side: 32; onBar: true; size: 19; color: Theme.paper; focusPolicy: Qt.NoFocus; activeFocusOnTab: false }
    Glass { anchors.fill: parent; radius: 21; place: window.width }
    Row {
        x: 5; y: 5
        spacing: 5
        Cell { name: "minimize"; tip: "Minimize"; onClicked: window.showMinimized() }
        Cell { name: "maximize"; tip: window.floating ? "Maximize" : "Restore"; onClicked: window.toggleMaximized() }
        Cell { name: "close"; tip: "Close"; onClicked: Qt.quit() }
    }
}
