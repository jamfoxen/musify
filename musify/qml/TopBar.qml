import QtQuick
import QtQuick.Controls.Basic
import "."

// Back and forward and search, floating over a region that drags the window.
Item {
    id: bar
    height: 74
    function focusSearch() { search.forceActiveFocus(); search.selectAll() }

    MouseArea { anchors.fill: parent; hoverEnabled: true }  // songs passing underneath aren't clickable here
    DragArea { anchors.fill: parent }
    Glass { x: 12; y: 16; width: 79; height: 42; radius: 21; place: bar.x }
    Row {
        id: history
        x: 17
        y: 21
        spacing: 5
        IconButton { name: "left"; tip: "Back"; side: 32; onBar: true; size: 20; color: Theme.paper; enabled: app.canGoBack; onClicked: app.back() }
        IconButton { name: "right"; tip: "Forward"; side: 32; onBar: true; size: 20; color: Theme.paper; enabled: app.canGoForward; onClicked: app.forward() }
    }
    TextField {
        id: search
        anchors.left: history.right
        anchors.leftMargin: 15
        y: 16
        width: Math.min(400, (update.visible ? update.x : bar.width - 132) - x - 10)
        height: 42
        leftPadding: 40
        rightPadding: 34
        verticalAlignment: TextInput.AlignVCenter
        placeholderText: "Search songs, artists, albums"
        placeholderTextColor: Theme.haze
        color: Theme.paper
        selectionColor: Theme.amber
        selectedTextColor: Theme.amberInk
        font.family: Theme.body
        font.pixelSize: 14
        onTextEdited: app.search(text)
        Keys.onEscapePressed: focus = false
        background: Glass {
            place: bar.x
            radius: 21
            Rectangle { anchors.fill: parent; radius: 21; color: Theme.soft; opacity: search.activeFocus ? 1 : search.hovered ? 0.5 : 0; Behavior on opacity { NumberAnimation { duration: 140 } } }
            Icon { x: 13; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 17; color: Theme.haze }
        }
        IconButton {
            anchors { right: parent.right; rightMargin: 5; verticalCenter: parent.verticalCenter }
            visible: search.text
            side: 32
            onBar: true
            name: "close"
            tip: "Clear"
            onClicked: { search.clear(); app.search("") }
        }
        Connections {
            target: app
            function onPageChanged() { if (search.text !== app.query) search.text = app.query }
        }
    }
    Pill {
        id: update
        readonly property var info: app.update
        x: bar.width - 132 - width - 12
        y: 16
        implicitHeight: 42
        visible: info.state !== "" && bar.width > 720
        iconName: "down"
        busy: info.state === "installing"
        enabled: !busy
        ink: info.state === "failed" ? Theme.rose : Theme.amber
        background: Glass { place: bar.width; radius: 21; focused: update.visualFocus }
        text: ({
            available: info.installable ? "Update to " + info.version : "Musify " + info.version + " is out",
            installing: "Installing " + info.version + "…",
            ready: "Restart to finish updating",
            failed: "Update failed, retry? (" + info.error + ")"
        })[info.state] || ""
        onClicked: app.installUpdate()
    }
}
