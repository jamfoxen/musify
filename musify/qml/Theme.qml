pragma Singleton
import QtQuick

// Colors shared with the qApp suite (qPlayer, qEffects): smoke glass, white ink. Amber is Musify's own.
QtObject {
    readonly property color ink: "#1b1922"        // behind everything
    readonly property color smoke: "#a5050407"    // glass over things that scroll
    readonly property color veil: "#59050407"     // glass over the backdrop alone
    readonly property color solid: "#24212b"      // tooltips
    readonly property color line: "#33ffffff"     // light on the top edge of glass
    readonly property color edge: "#0bffffff"     // and all around it, barely there
    readonly property color soft: "#21ffffff"
    readonly property color hover: "#29ffffff"
    readonly property color lit: "#38ffffff"
    readonly property color track: "#3dffffff"
    readonly property color paper: "#fcfcfc"
    readonly property color haze: "#cfccd6"
    readonly property color amber: "#f4b03e"
    readonly property color amberInk: "#2a1d05"
    readonly property color rose: "#ff9aab"
    readonly property var album: ["#3e8e8a", "#c4607a", "#c9963a", "#6b5bc2", "#4a78b8", "#6e8b4e", "#a0479a", "#8f8aad"]

    readonly property string body: "Onest"
    readonly property string display: "Bricolage Grotesque"

    function alpha(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
}
