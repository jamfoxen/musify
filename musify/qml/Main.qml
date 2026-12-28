import QtQuick
import QtQuick.Effects
import QtQuick.Window
import "."

Window {
    id: window
    title: "Musify"
    width: 1280
    height: 820
    minimumWidth: 560
    minimumHeight: 640
    visible: true
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint

    // Closing and minimizing keep the last shape, or the corners turn square as the window animates away.
    property bool floating: true
    readonly property real corner: floating ? 28 : 0
    property bool frosted: false  // set by frost.py once the desktop blurs what's behind
    readonly property bool compact: width < 1000 || height > width

    property bool wasMaximized: false
    function toggleFullscreen() {
        if (visibility === Window.FullScreen) {
            showNormal()
        } else {
            wasMaximized = visibility === Window.Maximized
            showFullScreen()
        }
    }
    // Wayland only leaves fullscreen to a normal window, so maximizing again is a second step.
    onVisibilityChanged: visibility => {
        if (visibility !== Window.Hidden && visibility !== Window.Minimized)
            floating = visibility === Window.Windowed
        if (visibility === Window.Windowed && wasMaximized) {
            wasMaximized = false
            Qt.callLater(showMaximized)
        }
    }
    function toggleMaximized() {
        if (visibility === Window.FullScreen)
            toggleFullscreen()
        else if (visibility === Window.Maximized)
            showNormal()
        else
            showMaximized()
    }

    Shortcut { sequence: "Space"; onActivated: app.togglePlay() }
    Shortcut { sequence: "F11"; onActivated: window.toggleFullscreen() }
    Shortcut { sequences: [StandardKey.Find]; onActivated: { if (app.sheet) app.toggleSheet(); bar.focusSearch() } }
    Shortcut {
        sequence: "Escape"
        onActivated: app.sheet ? app.toggleSheet() : window.visibility === Window.FullScreen ? window.toggleFullscreen() : undefined
    }

    // 0 in the library, 1 in Now playing. The player's glass stays and grows; the rest changes places.
    property real sheetT: app.sheet ? 1 : 0
    Behavior on sheetT { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
    readonly property real arrived: 1 - splash.opacity
    // Pages run under the glass: room to leave at their top and bottom.
    readonly property real topInset: 74
    readonly property real bottomInset: height - dock.y + 24

    // ---- everything the glass blurs
    Item {
        id: scene
        anchors.fill: parent
        Backdrop {
            anchors.fill: parent
            level: window.sheetT * app.level
            song: !app.sheet && app.page.kind === "collection" ? app.heading
                : app.song.track !== undefined ? app.song
                : app.homeShelves.length ? app.homeShelves[0].tiles[0] : app.localAlbums[0] || {}
        }
        Loader {
            id: page
            readonly property string key: app.page.kind + app.page.id
            property real arriving: 1
            anchors { left: parent.left; leftMargin: rail.x + rail.width; right: parent.right; top: parent.top; bottom: parent.bottom }
            source: app.page.kind === "home" ? "HomePage.qml" : "ListPage.qml"
            enabled: !app.sheet
            opacity: window.arrived * (1 - window.sheetT) * arriving
            visible: opacity > 0
            onKeyChanged: {
                if (item instanceof ListView)
                    item.positionViewAtBeginning()
                arrive.restart()
            }
            NumberAnimation { id: arrive; target: page; property: "arriving"; from: 0; to: 1; duration: 220; easing.type: Easing.OutCubic }
            // Songs dissolve under the glass instead of peeking out on its other side.
            layer.enabled: true
            layer.effect: MultiEffect { autoPaddingEnabled: false; maskEnabled: true; maskSource: edges }
        }
        Item {
            id: edges
            anchors.fill: page
            layer.enabled: true
            visible: false
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 24 / window.height; color: "transparent" }
                    GradientStop { position: 66 / window.height; color: "white" }
                    GradientStop { position: (dock.y + 30) / window.height; color: "white" }
                    GradientStop { position: (dock.y + dock.height * 0.8) / window.height; color: "transparent" }
                }
            }
        }
    }

    // ---- glass
    Item {
        anchors.fill: parent
        opacity: window.arrived
        visible: opacity > 0

        NowPlaying {
            anchors { fill: parent; bottomMargin: window.height - dock.y }
            enabled: app.sheet
            opacity: window.sheetT
            visible: opacity > 0
        }
        Item {
            anchors.fill: parent
            enabled: !app.sheet
            opacity: 1 - window.sheetT
            visible: opacity > 0
            TopBar { id: bar; anchors { left: rail.right; right: parent.right } }
            Rail { id: rail; compact: window.compact; x: 16; y: 16; height: window.height - 16 - 12 - 16 - 148 }
        }
        WindowControls { x: parent.width - width - 16; y: 16 }
        Dock { id: dock; x: 16; y: parent.height - height - 16; width: parent.width - 32; open: window.sheetT }
    }
    Splash { id: splash; anchors.fill: parent }

    // An invisible border that resizes the undecorated window.
    component Edge: MouseArea {
        property int edges
        enabled: window.floating
        onPressed: window.startSystemResize(edges)
    }
    Edge { edges: Qt.TopEdge; height: 5; anchors { top: parent.top; left: parent.left; right: parent.right } cursorShape: Qt.SizeVerCursor }
    Edge { edges: Qt.BottomEdge; height: 5; anchors { bottom: parent.bottom; left: parent.left; right: parent.right } cursorShape: Qt.SizeVerCursor }
    Edge { edges: Qt.LeftEdge; width: 5; anchors { left: parent.left; top: parent.top; bottom: parent.bottom } cursorShape: Qt.SizeHorCursor }
    Edge { edges: Qt.RightEdge; width: 5; anchors { right: parent.right; top: parent.top; bottom: parent.bottom } cursorShape: Qt.SizeHorCursor }
    Edge { edges: Qt.TopEdge | Qt.LeftEdge; width: 12; height: 12; anchors { top: parent.top; left: parent.left } cursorShape: Qt.SizeFDiagCursor }
    Edge { edges: Qt.TopEdge | Qt.RightEdge; width: 12; height: 12; anchors { top: parent.top; right: parent.right } cursorShape: Qt.SizeBDiagCursor }
    Edge { edges: Qt.BottomEdge | Qt.LeftEdge; width: 12; height: 12; anchors { bottom: parent.bottom; left: parent.left } cursorShape: Qt.SizeBDiagCursor }
    Edge { edges: Qt.BottomEdge | Qt.RightEdge; width: 12; height: 12; anchors { bottom: parent.bottom; right: parent.right } cursorShape: Qt.SizeFDiagCursor }
}
