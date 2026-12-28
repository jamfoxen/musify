"""Asks KDE to blur the desktop behind the window. Elsewhere the window simply stays solid."""

import ctypes

from PyQt6 import sip
from PyQt6.QtCore import QObject, QRectF, QTimer
from PyQt6.QtGui import QPainterPath, QRegion

LIBRARY = "libKF6WindowSystem.so.6"  # not written inside CDLL(), or PyInstaller bundles it with a second Qt's parts
BLUR_BEHIND = 7  # KWindowEffects::BlurBehind


class Frost(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window, self.tries = window, 0
        try:
            lib = ctypes.CDLL(LIBRARY)
            self.available = lib._ZN14KWindowEffects17isEffectAvailableENS_6EffectE
            self.blur = lib._ZN14KWindowEffects16enableBlurBehindEP7QWindowbRK7QRegion
        except (OSError, AttributeError):
            return
        self.available.argtypes, self.available.restype = [ctypes.c_int], ctypes.c_bool
        self.blur.argtypes, self.blur.restype = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p], None
        self._look()

    def _look(self):
        """The first answer is always no: the desktop is only asked then, and replies later."""
        self.tries += 1
        if self.available(BLUR_BEHIND):
            for change in (self.window.widthChanged, self.window.heightChanged, self.window.visibilityChanged):
                change.connect(self._apply)
            self._apply()
            self.window.setProperty("frosted", True)
        elif self.tries < 20:
            QTimer.singleShot(100, self._look)

    def _apply(self, *_):
        shape, r = QPainterPath(), self.window.property("corner")
        shape.addRoundedRect(QRectF(0, 0, self.window.width(), self.window.height()), r, r)
        region = QRegion(shape.toFillPolygon().toPolygon())
        self.blur(sip.unwrapinstance(self.window), True, sip.unwrapinstance(region))
