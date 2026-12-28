import QtQuick
import QtQuick.Shapes
import "."

// A turning arc for "getting the song": clearly busy, unlike a paused play button.
Shape {
    id: spinner
    property real size: 16
    property color color: Theme.amber
    readonly property real stroke: Math.max(2, size * 0.11)

    width: size
    height: size
    preferredRendererType: Shape.CurveRenderer

    ShapePath {
        strokeColor: spinner.color
        strokeWidth: spinner.stroke
        fillColor: "transparent"
        capStyle: ShapePath.RoundCap
        PathAngleArc {
            centerX: spinner.size / 2
            centerY: spinner.size / 2
            radiusX: spinner.size / 2 - spinner.stroke
            radiusY: radiusX
            startAngle: 0
            sweepAngle: 250
        }
    }
    RotationAnimation on rotation { running: spinner.visible; from: 0; to: 360; duration: 1000; loops: Animation.Infinite }
}
