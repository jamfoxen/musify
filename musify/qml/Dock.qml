import QtQuick
import QtQuick.Controls.Basic
import "."

// The player: a floating bar with the queue ribbon on top. It grows as Now playing opens.
Item {
    id: dock
    readonly property bool narrow: width < 860
    property real open: 0  // 1 in Now playing
    height: 148 + 48 * open

    MouseArea { anchors.fill: parent; hoverEnabled: true }
    Glass { anchors.fill: parent; place: dock.y }

    Ribbon { id: ribbon; x: 14; y: 8; width: parent.width - 28; segment: 40 + 26 * dock.open; marks: dock.open }

    Item {
        anchors { top: ribbon.bottom; bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: 14; rightMargin: 14; bottomMargin: 6 }

        AbstractButton {
            id: card
            readonly property bool any: app.song.track !== undefined
            anchors.verticalCenter: parent.verticalCenter
            readonly property real room: controls.x - 16 - (fix.visible ? fix.width + 12 : heart.visible ? 46 : 0)
            // The heart sits right after the words, however long they are.
            width: fix.visible ? room : Math.min(room, 66 + Math.max(name.implicitWidth, detail.implicitWidth + (app.waiting ? 21 : 0)) + 8)
            height: 56
            enabled: any && !app.sheet
            opacity: 1 - dock.open
            visible: opacity > 0
            focusPolicy: Qt.TabFocus
            Accessible.name: "Open Now playing"
            Keys.onReturnPressed: clicked()
            onClicked: app.toggleSheet()
            contentItem: Item {
                Cover { id: art; side: 52; anchors.verticalCenter: parent.verticalCenter; visible: card.any; art: app.song.art || ""; seed: app.song.seed || 0 }
                Rectangle { anchors.fill: art; radius: 6; visible: card.visualFocus; color: "transparent"; border { width: 2; color: Theme.amber } }
                Column {
                    x: card.any ? 66 : 0
                    width: parent.width - x
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Label { id: name; width: parent.width; text: app.song.title || "Nothing playing"; font.pixelSize: 15; font.weight: Font.Medium }
                    Row {
                        width: parent.width
                        visible: card.any || app.notice
                        spacing: 8
                        Spinner { visible: app.waiting && !app.notice; size: 13; anchors.verticalCenter: parent.verticalCenter }
                        Label {
                            id: detail
                            width: parent.width
                            font.pixelSize: 13
                            color: app.notice ? Theme.rose : app.waiting ? Theme.amber : Theme.haze
                            text: app.notice || (app.waiting ? "Getting song…" : app.song.artist || "")
                            Tip { visible: app.notice && card.hovered; text: app.notice }
                        }
                    }
                }
            }
            HoverHandler { cursorShape: card.any ? Qt.PointingHandCursor : Qt.ArrowCursor }
        }
        HeartButton {
            id: heart
            anchors.verticalCenter: parent.verticalCenter
            x: card.width + 6
            visible: card.any && !fix.visible && card.visible
            opacity: card.opacity
            liked: app.song.liked || false
            onClicked: app.toggleLike(app.song.track)
        }
        Pill {
            // Offered after a download failed because yt-dlp is too old.
            visible: app.ytdlp && card.visible
            opacity: card.opacity
            id: fix
            anchors.verticalCenter: parent.verticalCenter
            x: controls.x - width - 16
            primary: true
            busy: app.ytdlp === "updating"
            enabled: !busy
            text: busy ? "Updating yt-dlp…" : "Update yt-dlp"
            onClicked: app.updateYtdlp()
        }

        Label {
            visible: dock.open > 0
            opacity: dock.open
            x: 4
            anchors.verticalCenter: parent.verticalCenter
            text: app.time(app.position) + " of " + app.time(app.song.duration || 0)
            font.weight: Font.DemiBold
            font.features: { "tnum": 1 }
        }
        Controls {
            id: controls
            few: dock.width < 688
            anchors.verticalCenter: parent.verticalCenter
            x: few ? output.x - width - 8 : (parent.width - width) / 2
        }

        Row {
            id: output
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            spacing: 4
            Label {
                visible: card.any && dock.width > 1080 && card.visible
                opacity: card.opacity
                anchors.verticalCenter: parent.verticalCenter
                rightPadding: 10
                color: Theme.haze
                font.pixelSize: 13
                font.features: { "tnum": 1 }
                text: app.time(app.position) + " of " + app.time(app.song.duration || 0) + ", " + app.minutes(app.queueSeconds - app.position) + " left"
            }
            IconButton { name: "lyrics"; tip: app.sheet ? "Back to the library" : "Now playing and lyrics"; lit: app.sheet; color: lit ? Theme.paper : Theme.haze; anchors.verticalCenter: parent.verticalCenter; enabled: card.any; onClicked: app.toggleSheet() }
            IconButton {
                name: "broadcast"
                anchors.verticalCenter: parent.verticalCenter
                tip: app.onDiscord ? "Showing on Discord. Click to stop" : "Show what you're playing on Discord"
                color: app.onDiscord ? Theme.amber : Theme.haze
                onClicked: app.toggleDiscord()
            }
            Volume { slim: dock.narrow; anchors.verticalCenter: parent.verticalCenter }
        }
    }
}
