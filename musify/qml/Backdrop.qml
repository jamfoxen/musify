import QtQuick
import QtQuick.Effects
import "."

// The cover you're looking at or listening to, blurred across the whole window. On KDE the
// blurred desktop shows through it.
Item {
    id: backdrop
    property var song: ({})  // anything with `art` and `seed`
    property real level: 0

    Rectangle {
        anchors.fill: parent
        radius: window.corner
        color: Theme.alpha(Theme.ink, window.frosted ? 0.66 : 1)
        border.color: "#26ffffff"
        Behavior on color { ColorAnimation { duration: 200 } }
    }
    Item { id: shape; anchors.fill: parent; layer.enabled: true; visible: false; Rectangle { anchors.fill: parent; radius: window.corner } }
    Cover { id: file; art: backdrop.song.art || ""; seed: backdrop.song.seed || 0; visible: false; side: 32 }

    // Two pictures take turns, so one cover dissolves into the next.
    component Layer: Item {
        id: layer
        property alias source: picture.source
        property bool on: false
        readonly property bool ready: picture.status === Image.Ready
        anchors.fill: parent
        opacity: on ? (window.frosted ? 0.45 : 0.85) + 0.15 * backdrop.level : 0
        visible: opacity > 0
        Behavior on opacity { enabled: fade.running; NumberAnimation { duration: 600; easing.type: Easing.InOutQuad } }
        Image { id: picture; anchors.fill: parent; visible: false; asynchronous: true }
        MultiEffect { anchors.fill: parent; source: picture; autoPaddingEnabled: false; blurEnabled: true; blur: 1; blurMax: 64; blurMultiplier: 1; saturation: 0.25; maskEnabled: true; maskSource: shape }
    }
    Timer { id: fade; interval: 650 }
    readonly property string source: song.seed === undefined ? "" : "image://cover/backdrop/" + (file.seed % 8) + "/" + encodeURIComponent(file.small)
    property bool first: false
    onSourceChanged: { if (first) b.source = source; else a.source = source; swap() }
    function swap() {
        const next = first ? b : a
        if (!next.ready)
            return
        fade.restart()
        a.on = first ? false : true
        b.on = first ? true : false
        first = !first
    }
    Layer { id: a; onReadyChanged: if (!backdrop.first) backdrop.swap() }
    Layer { id: b; onReadyChanged: if (backdrop.first) backdrop.swap() }
}
