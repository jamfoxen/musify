import QtQuick
import QtQuick.Effects
import QtQuick.Shapes
import "."

// Frosted panel, as in StreamTV: a blurred copy of whatever part of the scene is behind it,
// lit along the top edge instead of outlined.
Item {
    id: glass
    property color tint: Theme.smoke
    property real radius: 22
    property bool focused: false  // reached with the keyboard
    property var place: 0  // bind to anything that moves the panel without resizing it
    readonly property rect behind: {
        place; x; y; window.width; window.height
        const p = glass.mapToItem(scene, 0, 0)
        return Qt.rect(p.x, p.y, width, height)
    }

    RectangularShadow { anchors.fill: parent; radius: glass.radius; offset.y: 10; blur: 36; color: "#42000000" }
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
        blurMax: 64
        saturation: 0.9
        maskEnabled: true
        maskSource: shape
    }
    Rectangle { anchors.fill: parent; radius: glass.radius; color: glass.tint }
    Rectangle {
        anchors.fill: parent
        radius: glass.radius
        gradient: Gradient { GradientStop { position: 0; color: "#17ffffff" } GradientStop { position: 1; color: "#08ffffff" } }
        border { width: glass.focused ? 2 : 1; color: glass.focused ? Theme.amber : Theme.edge }
    }
    // A one pixel crescent that follows the top corners.
    Shape {
        anchors.fill: parent
        visible: !glass.focused
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            id: path
            readonly property real r: Math.min(glass.radius, glass.height / 2)
            fillColor: Theme.line
            strokeWidth: -1
            startX: 0; startY: path.r
            PathArc { x: path.r; y: 0; radiusX: path.r; radiusY: path.r }
            PathLine { x: glass.width - path.r; y: 0 }
            PathArc { x: glass.width; y: path.r; radiusX: path.r; radiusY: path.r }
            PathLine { x: glass.width; y: path.r + 1 }
            PathArc { x: glass.width - path.r; y: 1; radiusX: path.r; radiusY: path.r; direction: PathArc.Counterclockwise }
            PathLine { x: path.r; y: 1 }
            PathArc { x: 0; y: path.r + 1; radiusX: path.r; radiusY: path.r; direction: PathArc.Counterclockwise }
        }
    }
}
