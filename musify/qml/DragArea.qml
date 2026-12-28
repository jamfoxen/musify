import QtQuick

// Drag to move the window, double-click for fullscreen.
Item {
    DragHandler {
        target: null
        onActiveChanged: if (active && window.visibility !== Window.FullScreen) window.startSystemMove()
    }
    TapHandler { onDoubleTapped: window.toggleFullscreen() }
}
