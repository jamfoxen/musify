# RPM of the Python sources; Qt and PyQt come from Fedora. See scripts/package.sh.
# Not noarch on purpose: Musify looks for a download ending in <arch>.rpm to update itself.
%global debug_package %{nil}
Name:           musify
Version:        %{version}
Release:        1%{?dist}
Summary:        A music player for Linux with YouTube Music
License:        MIT
URL:            https://github.com/jamfoxen/musify
Requires:       python3-pyqt6 >= 6.9
Requires:       python3-mutagen
Requires:       qt6-qtdeclarative
Requires:       qt6-qtmultimedia
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
# Blurs the desktop behind the window on KDE.
Recommends:     kf6-kwindowsystem
Recommends:     yt-dlp
Recommends:     nodejs

%description
Musify plays music from a folder on your computer and your YouTube Music library,
with its own window design, synced lyrics and an optional Discord status.
YouTube songs need yt-dlp (and Node.js for YouTube's challenges).

%install
mkdir -p %{buildroot}%{_datadir}/musify
cp -r %{_sourcedir}/musify %{_sourcedir}/assets %{buildroot}%{_datadir}/musify/
install -Dm644 %{_sourcedir}/LICENSE %{buildroot}%{_datadir}/licenses/musify/LICENSE
install -Dm755 %{_sourcedir}/launcher %{buildroot}%{_bindir}/musify
install -Dm644 %{_sourcedir}/assets/musify.desktop %{buildroot}%{_datadir}/applications/musify.desktop
install -Dm644 %{_sourcedir}/assets/icons/musify.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/musify.svg
install -Dm644 %{_sourcedir}/assets/icons/musify-256.png %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/musify.png

%files
%license %{_datadir}/licenses/musify/LICENSE
%{_bindir}/musify
%{_datadir}/musify
%{_datadir}/applications/musify.desktop
%{_datadir}/icons/hicolor/scalable/apps/musify.svg
%{_datadir}/icons/hicolor/256x256/apps/musify.png
