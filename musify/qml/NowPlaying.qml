import QtQuick
import QtQuick.Effects
import "."

// What's on, over its own blurred cover: art that moves with the music, and lyrics.
Item {
    id: sheet
    readonly property bool portrait: width < 900 || window.height > width
    readonly property var song: app.song
    property color tone: app.songColor
    Behavior on tone { ColorAnimation { duration: 480 } }
    readonly property real level: app.level

    Item {
        id: top
        width: parent.width
        height: 74
        DragArea { anchors.fill: parent }
        Pill { id: back; x: 16; y: 16; implicitHeight: 42; iconName: "down"; text: "Library"; onClicked: app.toggleSheet()
            background: Glass { outline: back.visualFocus ? Theme.amber : Theme.line } }
        Label {
            visible: !sheet.portrait
            anchors.horizontalCenter: parent.horizontalCenter
            y: 16
            height: 42
            width: Math.min(implicitWidth, parent.width - 400)
            text: "Playing from " + (sheet.song.from || "")
            color: Theme.haze
            font.pixelSize: 13
        }
    }
    Item {
        id: stage
        anchors { top: top.bottom; bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: sheet.portrait ? 36 : 64; rightMargin: anchors.leftMargin; bottomMargin: 20 }
        readonly property real side: sheet.portrait ? Math.max(160, Math.min(width, height * 0.42)) : Math.max(200, Math.min(height - 90, width * 0.4, 560))

        Item {
            id: art
            x: sheet.portrait ? (stage.width - width) / 2 : 0
            y: sheet.portrait ? 10 : (stage.height - stage.side - 60) / 2
            width: stage.side
            height: stage.side
            RectangularShadow {
                anchors.fill: parent
                scale: sleeve.scale
                radius: 18
                offset.y: 16
                blur: 50 + 80 * sheet.level
                color: Theme.alpha(Qt.tint("black", Theme.alpha(sheet.tone, 0.35 + 0.5 * sheet.level)), 0.4 + 0.35 * sheet.level)
            }
            Cover {
                id: sleeve
                side: stage.side
                large: true
                art: sheet.song.art || ""
                seed: sheet.song.seed || 0
                scale: 1 + 0.025 * sheet.level
                Behavior on scale { NumberAnimation { duration: 60 } }
            }
        }
        // The last couple of seconds of loudness, newest on the right.
        Row {
            id: trail
            anchors { top: art.bottom; topMargin: 24; left: art.left }
            height: 36
            spacing: 3
            Repeater {
                model: 56
                Rectangle {
                    required property int index
                    readonly property real v: app.levels[index] || 0
                    width: (stage.side - 55 * 3) / 56
                    height: 3 + 33 * v
                    y: (36 - height) / 2
                    radius: width / 2
                    color: Qt.tint(sheet.tone, Theme.alpha(Theme.paper, 0.35))
                    opacity: (0.18 + 0.82 * v) * (0.35 + 0.65 * index / 56)
                }
            }
        }
        Item {
            x: sheet.portrait ? 0 : stage.side + 64
            y: sheet.portrait ? stage.side + 90 : art.y
            width: stage.width - x
            height: sheet.portrait ? stage.height - y : stage.side + 60

            Item {
                id: words
                width: parent.width
                height: title.height + artist.height + status.height + 16
                Text {
                    id: title
                    width: Math.min(implicitWidth, parent.width - 52)
                    text: sheet.song.title || ""
                    textFormat: Text.PlainText
                    color: Theme.paper
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    font.family: Theme.display
                    font.weight: Font.Bold
                    font.pixelSize: sheet.portrait ? 32 : 40
                }
                HeartButton { x: title.width + 12; y: 6; side: 40; size: 22; liked: sheet.song.liked || false; onClicked: app.toggleLike(sheet.song.track) }
                Label {
                    id: artist
                    y: title.height + 6
                    width: parent.width
                    text: (sheet.song.artist || "") + (sheet.song.album ? ", from " + sheet.song.album : "")
                    color: Theme.haze
                    font.pixelSize: 15
                }
                Row {
                    id: status
                    y: artist.y + artist.height + 10
                    height: visible ? 34 : 0
                    visible: app.notice || app.waiting
                    spacing: 10
                    Spinner { visible: app.waiting && !app.notice; anchors.verticalCenter: parent.verticalCenter }
                    Label {
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, words.width - 170)
                        text: app.notice || "Getting song…"
                        color: app.notice ? Theme.rose : Theme.amber
                    }
                    Pill { visible: app.ytdlp; primary: true; busy: app.ytdlp === "updating"; enabled: !busy; text: busy ? "Updating yt-dlp…" : "Update yt-dlp"; onClicked: app.updateYtdlp() }
                }
            }
            Lyrics {
                anchors { top: words.bottom; topMargin: 20; bottom: parent.bottom }
                width: parent.width
            }
        }
    }
}
