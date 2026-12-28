import os
import signal
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"


def _bundle_env():
    """Inside the AppImage: give programs Musify starts (Firefox, yt-dlp) the system's libraries
    instead of the bundled ones, and point Python at the system's certificates."""
    original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    os.environ.pop("LD_LIBRARY_PATH", None)
    if original:
        os.environ["LD_LIBRARY_PATH"] = original
    for bundle in ("/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/ssl/ca-bundle.pem"):
        if os.path.exists(bundle):
            os.environ.setdefault("SSL_CERT_FILE", bundle)
            break


def main():
    if getattr(sys, "frozen", False):
        _bundle_env()

    from PyQt6.QtCore import QUrl
    from PyQt6.QtGui import QFontDatabase, QGuiApplication, QIcon
    from PyQt6.QtQml import QQmlApplicationEngine

    from .app import App
    from .covers import Covers
    from .frost import Frost
    from .icons import Icons
    from .library import default_root

    qt = QGuiApplication(sys.argv)
    qt.setApplicationName("musify")
    qt.setDesktopFileName("musify")  # Wayland takes the icon from musify.desktop
    qt.setWindowIcon(QIcon(str(ASSETS / "icons/musify-256.png")))
    for font in (ASSETS / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))

    args = qt.arguments()[1:]
    app = App(Path(args[0]) if args else default_root())
    engine = QQmlApplicationEngine()
    engine.addImageProvider("icon", Icons())
    engine.addImageProvider("cover", Covers())
    engine.rootContext().setContextProperty("app", app)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml/Main.qml")))
    if not engine.rootObjects():
        return 1
    frost = Frost(engine.rootObjects()[0])  # noqa: F841 - Python would drop it before KDE answers otherwise
    for name in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH"):
        if getattr(sys, "frozen", False):
            os.environ.pop(name, None)  # set by the bundle; Firefox's file dialogs would trip on them
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    code = qt.exec()
    app.shutdown()
    # Worker threads may still wait on the network or Firefox; nothing they do matters now.
    sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    sys.exit(main())
