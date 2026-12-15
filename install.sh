#!/bin/sh
# Adds `sp-browser` to ~/.local/bin and an app-menu entry. Re-run after moving the folder.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
ln -sf "$DIR/sp-browser" "$HOME/.local/bin/sp-browser"
cat > "$HOME/.local/share/applications/sp-browser.desktop" <<DESK
[Desktop Entry]
Name=Standard Procedures Server Browser
Comment=Browse Standard Procedures lobbies with distance, filters and quick join
Exec="$DIR/sp-browser"
Icon=steam_icon_3585490
Type=Application
Categories=Game;
StartupWMClass=sp-browser
DESK
python3 -I "$DIR/extract_maps.py" || true
echo "Installed. Run: sp-browser"
