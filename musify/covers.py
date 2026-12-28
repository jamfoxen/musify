"""Album art for the window: image://cover/<shape>/<seed>/<encoded url of the file>.

<shape> is a corner radius as a share of the side, or "backdrop" for the tiny, darkened copy that is
blurred behind the whole window. Without a readable file it draws a cover from the seed.
"""

from urllib.parse import unquote

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QUrl
from PyQt6.QtGui import QBrush, QColor, QImage, QImageReader, QPainter, QPainterPath, QPen
from PyQt6.QtQuick import QQuickImageProvider

from .library import ALBUM_COLORS

PAPER, INK = QColor("#fcfcfc"), QColor("#1b1922")
AVERAGE_LIGHT, PEAK_LIGHT = 72, 96  # of a backdrop, 0-255: white text still reads on it


def _read(url, side):
    """The file's picture, cropped to a square."""
    reader = QImageReader(QUrl(url).toLocalFile())
    reader.setDecideFormatFromContent(True)
    size = reader.size()
    if size.isValid():
        reader.setScaledSize(size.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
    img = reader.read()
    if img.isNull():
        return img
    img = img.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    return img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)


def _draw(seed, side):
    """A generated cover, in the style of the first Figma mocks."""
    img = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
    tone, style = QColor(ALBUM_COLORS[seed % len(ALBUM_COLORS)]), seed % 4
    img.fill(INK if style == 1 else tone)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(side, side)
    p.setPen(Qt.PenStyle.NoPen)
    if style == 0:  # a sun over water
        p.setBrush(PAPER)
        p.drawEllipse(QRectF(0.25, 0.2, 0.5, 0.5))
        p.setOpacity(0.6)
        p.fillRect(QRectF(0, 0.58, 1, 0.42), INK)
    elif style == 1:  # bars
        p.setBrush(tone)
        for i, width in enumerate((0.62, 0.8, 0.4, 0.72, 0.52, 0.3)):
            p.setOpacity(1 - i * 0.1)
            p.drawRoundedRect(QRectF(0.1, 0.12 + i * 0.13, width, 0.09), 0.045, 0.045)
    elif style == 2:  # rings
        p.setOpacity(0.55)
        p.setPen(QPen(PAPER, 0.012))
        for width in (0.4, 0.3, 0.2):
            p.drawEllipse(QPointF(0.56, 0.56), width, width)
    else:  # a disc and a stamp
        p.setBrush(INK)
        p.setOpacity(0.7)
        p.drawEllipse(QRectF(0.07, 0.39, 0.54, 0.54))
        p.setOpacity(0.9)
        p.fillRect(QRectF(0.62, 0.16, 0.22, 0.22), PAPER)
    p.end()
    return img


def _backdrop(img):
    """Melts a cover into a few soft patches, dark enough for the words over them."""
    smooth, stretch = Qt.TransformationMode.SmoothTransformation, Qt.AspectRatioMode.IgnoreAspectRatio
    img = img.scaled(6, 6, stretch, smooth)
    pixels = [img.pixelColor(x, y) for x in range(6) for y in range(6)]
    light = [0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue() for c in pixels]
    keep = min(1, AVERAGE_LIGHT / max(1, sum(light) / 36), PEAK_LIGHT / max(1, *light))
    p = QPainter(img)
    p.setOpacity(1 - keep)
    p.fillRect(img.rect(), Qt.GlobalColor.black)
    p.end()
    return img.scaled(64, 64, stretch, smooth)


class Covers(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, id, size):
        shape, seed, url = id.split("/", 2)
        side = 32 if shape == "backdrop" else max(size.width(), size.height(), 16)
        img = _read(unquote(url) if url.startswith("file%3A") else url, side) if url else QImage()
        if img.isNull():
            img = _draw(int(seed), side)
        if shape == "backdrop":
            img = _backdrop(img.convertToFormat(QImage.Format.Format_RGB32))
        else:
            out = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
            out.fill(Qt.GlobalColor.transparent)
            path = QPainterPath()
            path.addRoundedRect(QRectF(0, 0, side, side), side * float(shape), side * float(shape))
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.fillPath(path, QBrush(img))
            p.end()
            img = out
        return img, QSize(img.size())
