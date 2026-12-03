#!/bin/sh
# Installs PDFtk GUI for the current user / Instala o PDFtk GUI para o usuário atual
set -e
here=$(cd "$(dirname "$0")" && pwd)
dest="$HOME/.local/share/pdftk-gui"
mkdir -p "$dest/icons" "$HOME/.local/bin" "$HOME/.local/share/applications" \
         "$HOME/.local/share/icons/hicolor/scalable/apps"
cp -f "$here/pdftk_gui.py" "$dest/"
cp -f "$here/icons/pdftk-gui.svg" "$dest/icons/"
cp -f "$here/icons/pdftk-gui.svg" "$HOME/.local/share/icons/hicolor/scalable/apps/"
chmod +x "$dest/pdftk_gui.py"
ln -sf "$dest/pdftk_gui.py" "$HOME/.local/bin/pdftk-gui"
cp -f "$here/pdftk-gui.desktop" "$HOME/.local/share/applications/"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "OK: pdftk-gui (~/.local/bin/pdftk-gui)"
