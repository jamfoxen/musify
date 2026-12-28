import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: lyrics
    readonly property var info: app.lyrics
    readonly property bool any: info.lines.length > 0

    Column {
        visible: !lyrics.any
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(parent.width, 520)
        spacing: 10
        Label {
            width: parent.width
            text: lyrics.info.loading ? "Looking for lyrics…" : "No lyrics for this song"
            font.family: Theme.display
            font.weight: Font.DemiBold
            font.pixelSize: 26
            opacity: 0.6
        }
        Label {
            visible: !lyrics.info.loading
            width: parent.width
            wrapMode: Text.Wrap
            lineHeight: 1.25
            color: Theme.haze
            text: "Musify looks on LRCLIB and YouTube Music, or reads an .lrc file saved next to a local song with the same name."
        }
    }
    ListView {
        id: lines
        visible: lyrics.any
        anchors { fill: parent; bottomMargin: 28 }
        clip: true
        spacing: 14
        model: lyrics.info.lines
        boundsBehavior: Flickable.StopAtBounds
        // Timed lyrics follow the song; plain ones are a page you scroll yourself.
        interactive: !lyrics.info.synced
        currentIndex: lyrics.info.synced ? app.lyricLine : -1
        highlightRangeMode: lyrics.info.synced ? ListView.StrictlyEnforceRange : ListView.NoHighlightRange
        preferredHighlightBegin: height * 0.3
        preferredHighlightEnd: height * 0.3 + 40
        highlightMoveDuration: 420
        ScrollBar.vertical: Bar { visible: !lyrics.info.synced }

        delegate: Text {
            required property string modelData
            required property int index
            readonly property bool now: index === app.lyricLine
            width: ListView.view.width - 16
            text: modelData
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            color: Theme.paper
            opacity: !lyrics.info.synced ? 0.85 : now ? 1 : index < app.lyricLine - 2 ? 0 : index < app.lyricLine ? 0.3 : 0.48
            font.family: Theme.display
            font.weight: Font.DemiBold
            font.pixelSize: lyrics.info.synced ? 28 : 21
            Behavior on opacity { NumberAnimation { duration: 300 } }
        }
    }
    Label {
        visible: lyrics.any && lyrics.info.source
        anchors.bottom: parent.bottom
        text: "Lyrics from " + lyrics.info.source
        font.pixelSize: 13
        color: Theme.haze
    }
}
