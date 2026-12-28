"""Icon set from the Figma design, drawn as SVG and tinted on request: image://icon/<name>/<rrggbb>."""

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtQuick import QQuickImageProvider
from PyQt6.QtSvg import QSvgRenderer

SOLID = 'fill="#000" stroke="none"'
HEART = "M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"
ICONS = {
    "play": f'<path d="M7 4.6v14.8a.7.7 0 0 0 1.05.6l12-7.4a.7.7 0 0 0 0-1.2l-12-7.4A.7.7 0 0 0 7 4.6z" {SOLID}/>',
    "pause": f'<rect x="6" y="4.5" width="4" height="15" rx="1.2" {SOLID}/><rect x="14" y="4.5" width="4" height="15" rx="1.2" {SOLID}/>',
    "prev": f'<path d="M19 5.5v13a.6.6 0 0 1-.95.5L9 12.5a.6.6 0 0 1 0-1l9.05-6.5a.6.6 0 0 1 .95.5z" {SOLID}/><rect x="5" y="5" width="2.4" height="14" rx="1.2" {SOLID}/>',
    "next": f'<path d="M5 5.5v13a.6.6 0 0 0 .95.5L15 12.5a.6.6 0 0 0 0-1L5.95 5A.6.6 0 0 0 5 5.5z" {SOLID}/><rect x="16.6" y="5" width="2.4" height="14" rx="1.2" {SOLID}/>',
    "shuffle": '<path d="M2 18h1.4c1.3 0 2.5-.6 3.3-1.7l6.1-8.6c.7-1.1 2-1.7 3.3-1.7H22"/><path d="m18 2 4 4-4 4"/><path d="M2 6h1.9c1.5 0 2.9.9 3.6 2.2"/><path d="M22 18h-5.9c-1.3 0-2.6-.7-3.3-1.8l-.5-.8"/><path d="m18 14 4 4-4 4"/>',
    "repeat": '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/>',
    "heart": f'<path d="{HEART}"/>',
    "heartFill": f'<path d="{HEART}" fill="#000"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    "home": '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
    "library": '<path d="M5 4v16M10 4v16M14.5 4.5l4.5 15.5"/>',
    "volume": '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M19 5a10 10 0 0 1 0 14"/>',
    "mute": '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="m22 9-6 6M16 9l6 6"/>',
    "broadcast": '<circle cx="12" cy="12" r="2"/><path d="M16.2 7.8a6 6 0 0 1 0 8.4M7.8 16.2a6 6 0 0 1 0-8.4M19.1 4.9a10 10 0 0 1 0 14.2M4.9 19.1a10 10 0 0 1 0-14.2"/>',
    "lyrics": '<path d="M4 6h16M4 12h10M4 18h7"/>',
    "down": '<path d="m6 9 6 6 6-6"/>',
    "left": '<path d="m14 7-5 5 5 5"/>',
    "right": '<path d="m10 7 5 5-5 5"/>',
    "minimize": '<path d="M7 12h10"/>',
    "maximize": '<path d="M8 10V8h2M16 14v2h-2M14 8h2v2M10 16H8v-2"/>',
    "close": '<path d="m8 8 8 8M16 8l-8 8"/>',
}


class Icons(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, id, size):
        name, color = id.split("/")
        svg = (
            f'<svg viewBox="0 0 24 24" fill="none" stroke="#{color}" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg">{ICONS[name]}</svg>'
        ).replace("#000", f"#{color}")
        img = QImage(size if size.isValid() else QSize(24, 24), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        painter = QPainter(img)
        QSvgRenderer(svg.encode()).render(painter)
        painter.end()
        return img, img.size()
