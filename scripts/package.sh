#!/usr/bin/env bash
# Builds the RPM (needs rpmbuild) and the AppImage into dist/. The AppImage needs uv, and
# kf6-kwindowsystem for the desktop blur on KDE.
# Downloads appimagetool into ~/.cache/musify-build the first time.
set -euo pipefail
cd "$(dirname "$0")/.."

version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' musify/__init__.py)
arch=$(uname -m)
dist="$PWD/dist"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$dist"

top="$work/rpm"
mkdir -p "$top/SOURCES"
cp -r musify assets LICENSE "$top/SOURCES/"
find "$top/SOURCES" -name __pycache__ -prune -exec rm -r {} +
cp packaging/musify "$top/SOURCES/launcher"
rpmbuild -bb packaging/musify.spec --define "_topdir $top" --define "version $version" --quiet
cp "$top"/RPMS/*/*.rpm "$dist/"

tool="${XDG_CACHE_HOME:-$HOME/.cache}/musify-build/appimagetool-$arch.AppImage"
if [ ! -x "$tool" ]; then
    mkdir -p "$(dirname "$tool")"
    curl -fsSL -o "$tool" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$arch.AppImage"
    chmod +x "$tool"
fi
uv run --group package pyinstaller packaging/musify --name musify --noconfirm --log-level WARN \
    --paths . --add-data "$PWD/musify/qml:musify/qml" --add-data "$PWD/assets:assets" \
    --distpath "$work" --workpath "$work/build" --specpath "$work"
app="$work/Musify.AppDir"
mkdir -p "$app/usr"
mv "$work/musify" "$app/usr/musify"
# Parts of Qt that Musify never loads.
qt="$app/usr/musify/_internal/PyQt6/Qt6"
rm -rf "$qt"/qml/{QtQuick3D,QtDesignStudio,QtTest,QtBluetooth,QtNfc,QtPositioning,QtSensors,QtTextToSpeech,QtWebSockets,QtRemoteObjects} \
    "$qt"/qml/QtQuick/Controls/{Fusion,Imagine,Material,Universal,FluentWinUI3} "$qt"/translations \
    "$qt"/lib/libQt6{Quick3D,Designer,Bluetooth,Nfc,Sensors,TextToSpeech,WebSockets,RemoteObjects,Test,QuickControls2Fusion,QuickControls2Imagine,QuickControls2Material,QuickControls2Universal,QuickControls2FluentWinUI3}*
# KDE's library that asks for the blur, and its Wayland half. They only load into the Qt they were built for.
blur=/usr/lib64/qt6/plugins/kf6/kwindowsystem/KF6WindowSystemKWaylandPlugin.so
minor=$(uv run python -c 'from PyQt6.QtCore import qVersion; print(".".join(qVersion().split(".")[:2]))')
if grep -qa "Qt_${minor}_PRIVATE_API" "$blur"; then
    install -Dm755 "$blur" "$qt/plugins/kf6/kwindowsystem/$(basename "$blur")"
    install -m755 /usr/lib64/libKF6WindowSystem.so.6 "$app/usr/musify/_internal/"
    for lib in "$qt/plugins/kf6/kwindowsystem/$(basename "$blur")" "$app/usr/musify/_internal/libKF6WindowSystem.so.6"; do
        uv run python scripts/relabel.py "$lib" "Qt_${minor}_PRIVATE_API" Qt_6_PRIVATE_API
    done
else
    echo "WARNING: no KDE blur library for Qt $minor here, so this AppImage won't blur the desktop. Match PyQt6 in pyproject.toml to the system's Qt." >&2
fi
install -Dm644 assets/musify.desktop "$app/usr/share/applications/musify.desktop"
install -Dm644 assets/icons/musify.svg "$app/usr/share/icons/hicolor/scalable/apps/musify.svg"
install -Dm644 assets/icons/musify-256.png "$app/usr/share/icons/hicolor/256x256/apps/musify.png"
cp assets/musify.desktop "$app/musify.desktop"
cp assets/icons/musify-256.png "$app/musify.png"
printf '#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/musify/musify" "$@"\n' > "$app/AppRun"
chmod +x "$app/AppRun"
ARCH="$arch" "$tool" --no-appstream "$app" "$dist/Musify-$version-$arch.AppImage" >/dev/null 2>&1 \
    || ARCH="$arch" APPIMAGE_EXTRACT_AND_RUN=1 "$tool" --no-appstream "$app" "$dist/Musify-$version-$arch.AppImage"

ls -lh "$dist"
