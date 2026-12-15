#!/bin/sh
# Adds `sp-browser` to ~/.local/bin and an app-menu entry. Re-run after moving the folder.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/scalable/apps"
cp "$DIR/web/icon.svg" "$HOME/.local/share/icons/hicolor/scalable/apps/sp-server-browser.svg"
ln -sf "$DIR/sp-browser" "$HOME/.local/bin/sp-browser"
cat > "$HOME/.local/share/applications/sp-browser.desktop" <<DESK
[Desktop Entry]
Name=Standard Procedures Server Browser
GenericName=SP Server Browser
Keywords=SP;sp;server;browser;lobby;lobbies;standard;procedures;multiplayer;join;
Comment=Browse Standard Procedures lobbies with distance, filters and quick join
Exec="$DIR/sp-browser"
Icon=sp-server-browser
Type=Application
Categories=Game;
StartupWMClass=sp-browser
DESK
python3 -I "$DIR/extract_maps.py" || true
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
echo "Installed. Run: sp-browser"
