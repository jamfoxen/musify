import QtQuick
import "."

// The queue drawn as one strip: each song a segment as wide as it is long, tinted by its
// cover, with an amber needle at the current position. Click the current song to seek, a
// later one to jump to it.
Item {
    id: ribbon
    property real segment: 40        // height of the strip
    property real marks: 0           // 1 shows "in 5 min" under each segment
    readonly property bool tall: segment > 50
    readonly property real gap: 3
    readonly property real radius: 9
    readonly property var songs: app.ribbon
    readonly property real played: songs.length ? Math.min(1, app.position / songs[0].secs) : 0

    // The song that just ended shrinks out of the front while the rest slides left.
    property var leaving: ({ secs: 0, color: "transparent" })
    property real leave: 0
    property real reveal: songs.length ? 1 : 0
    Behavior on reveal { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }

    readonly property var places: {
        const sizes = [leaving.secs * leave].concat(songs.map(s => s.secs))
        const total = sizes.reduce((a, b) => a + b, 0) || 1
        const lead = gap * leave
        const room = width - gap * Math.max(0, songs.length - 1) - lead
        const out = []
        let x = 0
        sizes.forEach((s, i) => {
            const w = room * s / total
            out.push({ x: x, width: Math.max(i ? 3 : 0, w) })
            x += w + (i ? gap : lead)
        })
        return out
    }

    implicitHeight: 8 + segment + 4 + 22 * marks

    Connections {
        target: app
        function onSongLeft(secs, color) { ribbon.leaving = { secs: secs, color: color }; leaveAnim.restart() }
    }
    NumberAnimation { id: leaveAnim; target: ribbon; property: "leave"; from: 1; to: 0; duration: 480; easing.type: Easing.InOutCubic }

    Rectangle {
        y: 8
        width: parent.width
        height: ribbon.segment
        radius: ribbon.radius
        color: Theme.line
        opacity: 0.55 * (1 - ribbon.reveal)
        Label {
            anchors.centerIn: parent
            visible: !ribbon.songs.length
            text: "Pick a song and the queue lines up here"
            color: Theme.haze
            font.pixelSize: 13
        }
    }
    Rectangle {
        y: 8
        width: ribbon.places[0].width
        height: ribbon.segment
        radius: Math.min(ribbon.radius, width / 2)
        color: ribbon.leaving.color
        opacity: ribbon.leave
    }
    Repeater {
        model: ribbon.songs
        Item {
            id: seg
            required property var modelData
            required property int index
            readonly property var place: ribbon.places[index + 1] || { x: 0, width: 0 }
            readonly property bool first: index === 0
            x: place.x
            y: 8
            width: place.width * ribbon.reveal
            height: ribbon.segment

            Rectangle {
                anchors.fill: parent
                radius: Math.min(ribbon.radius, width / 2)
                color: seg.modelData.color
                opacity: (seg.first ? 0.5 : 0.36) + (mouse.over === seg.index ? 0.14 : 0)
                Behavior on opacity { NumberAnimation { duration: 120 } }
            }
            Rectangle {
                visible: seg.first
                width: parent.width * ribbon.played
                height: parent.height
                topLeftRadius: Math.min(ribbon.radius, width / 2)
                bottomLeftRadius: topLeftRadius
                topRightRadius: width > parent.width - 2 ? ribbon.radius : 0
                bottomRightRadius: topRightRadius
                color: seg.modelData.color
            }
            Column {
                visible: seg.width > 44
                x: 12
                width: seg.width - 20
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1
                Label { width: parent.width; text: seg.modelData.title; font.pixelSize: ribbon.tall ? 14 : 13; font.weight: seg.first ? Font.DemiBold : Font.Medium; opacity: seg.first ? 1 : 0.85 }
                Label { visible: ribbon.tall; width: parent.width; text: seg.modelData.artist; font.pixelSize: 13; color: Theme.alpha(Theme.paper, 0.72) }
            }
            Label {
                visible: ribbon.marks > 0 && seg.width > 56
                opacity: ribbon.marks
                y: ribbon.segment + 8
                width: seg.width
                font.pixelSize: 13
                color: seg.first ? Theme.amber : Theme.haze
                text: seg.first ? "Now" : "In " + app.minutes(seg.modelData.ahead - app.position)
            }
        }
    }
    MouseArea {
        id: mouse
        y: 4
        width: parent.width
        height: ribbon.segment + 8
        hoverEnabled: true
        enabled: ribbon.songs.length > 0
        cursorShape: Qt.PointingHandCursor
        readonly property int over: containsMouse ? find(mouseX) : -1
        readonly property real into: over === 0 ? Math.max(0, Math.min(1, (mouseX - ribbon.places[1].x) / ribbon.places[1].width)) : 0

        function find(x) {
            for (let i = 1; i < ribbon.places.length; i++)
                if (x <= ribbon.places[i].x + ribbon.places[i].width + ribbon.gap)
                    return i - 1
            return ribbon.songs.length - 1
        }
        onClicked: over === 0 ? app.seek(into) : app.jump(over)
    }
    // Where a click would land: the time in this song, or how long until a later one.
    Rectangle {
        readonly property var song: mouse.over >= 0 ? ribbon.songs[mouse.over] : null
        visible: song !== null && song !== undefined
        x: Math.max(0, Math.min(ribbon.width - width, mouse.mouseX - width / 2))
        y: -height + 2
        width: hint.implicitWidth + 16
        height: 26
        radius: 10
        color: Theme.solid
        Label {
            id: hint
            anchors.centerIn: parent
            font.pixelSize: 13
            text: !parent.visible ? "" : mouse.over === 0 ? app.time(mouse.into * parent.song.secs)
                : (parent.parent.places[mouse.over + 1].width < 120 ? parent.song.title + ", in " : "In ") + app.minutes(parent.song.ahead - app.position)
        }
    }
    // Needle.
    Item {
        visible: ribbon.songs.length > 0
        opacity: ribbon.reveal
        x: ribbon.places.length > 1 ? ribbon.places[1].x + ribbon.places[1].width * ribbon.played : 0
        Rectangle { x: -1.5; y: 2; width: 3; height: ribbon.segment + 12; radius: 1.5; color: Theme.amber }
        // The knob only shows when there is something to grab, as on the volume.
        Rectangle { x: -6; y: -2; width: 12; height: 12; radius: 6; color: Theme.amber; scale: mouse.over === 0 ? 1 : 0; Behavior on scale { NumberAnimation { duration: 140 } } }
    }
}
