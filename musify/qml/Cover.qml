import QtQuick
import "."

// Album art with soft corners. Until art arrives (or when there is none) it's a generated cover.
Item {
    id: cover
    property string art
    property int seed: 0
    property real side: 40
    property bool large: false  // full resolution, for Now playing
    readonly property real radius: side <= 64 ? 6 : side <= 240 ? 12 : 18

    property string small
    property string sharp

    width: side
    height: side

    function load() {
        small = app.art(art, false)
        sharp = large ? app.art(art, true) : ""
    }
    function picture(file) { return "image://cover/" + (radius / side).toFixed(3) + "/" + (seed % 8) + "/" + encodeURIComponent(file) }
    onArtChanged: load()
    Component.onCompleted: load()

    Connections {
        target: app
        function onArtReady(url, large, file) {
            if (url !== cover.art)
                return
            if (large)
                cover.sharp = cover.large ? file : ""
            else
                cover.small = file
        }
    }
    Image {
        anchors.fill: parent
        visible: full.status !== Image.Ready
        source: cover.visible ? cover.picture(cover.small) : ""
        sourceSize: cover.large ? Qt.size(320, 320) : Qt.size(cover.side, cover.side)
        asynchronous: true
    }
    Image {
        id: full
        anchors.fill: parent
        source: cover.sharp ? cover.picture(cover.sharp) : ""
        sourceSize: Qt.size(720, 720)
        asynchronous: true
        mipmap: true
    }
}
