"""Playback through Qt Multimedia, plus a loudness reading for the visuals."""

import array

from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudioBufferOutput, QAudioFormat, QAudioOutput, QMediaDevices, QMediaPlayer


class Audio(QObject):
    started = pyqtSignal(float)  # length in seconds
    ended = pyqtSignal()
    failed = pyqtSignal(str)
    moved = pyqtSignal("qint64")  # position in ms
    outputChanged = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.loaded = False
        self.level = 0.0  # RMS right now, before volume
        self._output = QAudioOutput()
        self._player = QMediaPlayer()
        self._player.setAudioOutput(self._output)
        # A small mono copy of what's playing is plenty to measure loudness.
        fmt = QAudioFormat()
        fmt.setSampleRate(8000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self._meter = QAudioBufferOutput(fmt)
        self._meter.audioBufferReceived.connect(self._measure)
        self._player.setAudioBufferOutput(self._meter)
        self._player.positionChanged.connect(self.moved)
        self._player.mediaStatusChanged.connect(self._status)
        self._player.errorOccurred.connect(self._error)
        # Follow the system when headphones are plugged in or out.
        self._devices = QMediaDevices()
        self._devices.audioOutputsChanged.connect(self._follow_device)

    @property
    def silent(self):
        return QMediaDevices.defaultAudioOutput().isNull()

    def _follow_device(self):
        self._output.setDevice(QMediaDevices.defaultAudioOutput())
        self.outputChanged.emit()

    def load(self, path):
        self._player.setSource(QUrl())  # Qt ignores a source it already has, which repeat-one needs
        self.loaded = True
        self._announced = False
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()

    def play(self):
        self._player.play()

    def pause(self):
        self._player.pause()

    def stop(self):
        self.loaded = False
        self._player.setSource(QUrl())

    def seek(self, ms):
        self._player.setPosition(ms)

    def set_volume(self, volume):
        self._output.setVolume(volume * volume)  # perceptual curve

    def _status(self, status):
        S = QMediaPlayer.MediaStatus
        if not self.loaded:
            return
        if status in (S.LoadedMedia, S.BufferedMedia) and not self._announced:
            self._announced = True
            self.started.emit(self._player.duration() / 1000)
        elif status == S.EndOfMedia:
            self.loaded = False
            self.ended.emit()

    def _error(self, _, message):
        if self.loaded:
            self.loaded = False
            self.failed.emit(message or "this file can't be played")

    def _measure(self, buffer):
        bits = buffer.constData()
        if not bits:
            return
        samples = array.array("h", bits.asstring(buffer.byteCount()))
        self.level = (sum(s * s for s in samples) / max(len(samples), 1)) ** 0.5 / 32768
