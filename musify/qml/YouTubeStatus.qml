import QtQuick
import "."

// The connect button, sign-in progress and errors.
Column {
    id: status
    property bool large: false
    readonly property string state_: app.youtube.state
    readonly property bool failed: state_ === "failed"

    visible: !["ready", "loading"].includes(state_)
    spacing: 12

    Label {
        width: parent.width
        visible: text
        wrapMode: Text.Wrap
        font.pixelSize: status.large ? 15 : 13
        lineHeight: 1.25
        color: status.failed ? Theme.rose : Theme.haze
        text: ({
            off: !status.large ? "" : "Sign in to bring in your playlists, liked songs and mixes. Musify uses your Firefox login, or opens a Firefox window to sign in.",
            connecting: "Looking for your YouTube login in Firefox…",
            signingIn: "Sign in to YouTube Music in the Firefox window, then close it. Musify picks up your login when it closes.",
            failed: app.youtube.error
        })[status.state_] || ""
    }
    Pill {
        visible: status.failed || status.state_ === "off"
        primary: true
        text: status.failed ? "Try again" : "Connect YouTube Music"
        onClicked: app.connectYouTube()
    }
}
