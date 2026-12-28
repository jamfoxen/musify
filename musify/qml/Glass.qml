import QtQuick
import QtQuick.Effects
import "."

// Frosted panel, as in qPlayer: a blurred copy of whatever part of the scene is behind it.
Item {
    id: glass
    property color tint: Theme.smoke
    property real radius: 18
    property color outline: Theme.line
    property real outlineWidth: 1
    property var place: 0  // bind to anything that moves the panel without resizing it
    readonly property rect behind: {
        place; x; y; window.width; window.height
        const p = glass.mapToItem(scene, 0, 0)
        return Qt.rect(p.x, p.y, width, height)
    }

    Item {
        id: shape
        anchors.fill: parent
        layer.enabled: true
        visible: false
        Rectangle { anchors.fill: parent; radius: glass.radius }
    }
    ShaderEffectSource {
        id: crop
        anchors.fill: parent
        visible: false
        sourceItem: scene
        live: glass.visible
        sourceRect: glass.behind
        textureSize: Qt.size(Math.max(1, glass.width / 4), Math.max(1, glass.height / 4))
    }
    MultiEffect {
        anchors.fill: parent
        source: crop
        autoPaddingEnabled: false
        blurEnabled: true
        blur: 1
        blurMax: 32
        saturation: 0.2
        maskEnabled: true
        maskSource: shape
    }
    Rectangle { anchors.fill: parent; radius: glass.radius; color: glass.tint; border { color: glass.outline; width: glass.outlineWidth } }
}
