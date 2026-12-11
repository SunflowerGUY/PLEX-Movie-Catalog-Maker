#!/usr/bin/env bash
# Builds a single-file Linux program from the newest PLEX CATALOG_v*-L.py:
#   dist/PLEX-CATALOG-linux           (always the latest build)
#   dist/PLEX CATALOG_v<version>-L     (named for its version)
# Needs: sudo apt install python3-tk python3-pip python3-venv fonts-liberation xdg-utils
cd "$(dirname "$0")" || exit 1
script=$(ls -1 "PLEX CATALOG_v"*"-L.py" 2>/dev/null | sort -V | tail -n 1)
[ -z "$script" ] && { echo "ERROR: no PLEX CATALOG_v*-L.py found."; exit 1; }
name="${script%.py}"
echo "Script: $script"

# a private Python environment for the build, so nothing is installed system-wide
python3 -m venv .build-venv || { echo "ERROR: python3 -m venv failed (sudo apt install python3-venv)."; exit 1; }
. .build-venv/bin/activate
python -m pip install --quiet pyinstaller customtkinter requests reportlab Pillow || exit 1

rm -rf build
# On Linux --add-data uses ':' between source and destination (Windows uses ';')
python -m PyInstaller --noconfirm --clean --onefile --name "$name" \
    --add-data "ARTWORK/PLEX Catalog Icon (v2).png:." \
    --add-data "ARTWORK/cup-of-coffee.png:." \
    --add-data "ARTWORK/film strip cat 04.jpg:." \
    --collect-data customtkinter \
    --hidden-import PIL._imagingtk --hidden-import PIL._tkinter_finder \
    "$script" || { echo "ERROR: PyInstaller build failed."; exit 1; }

cp -f "dist/$name" "dist/PLEX-CATALOG-linux"
chmod +x "dist/$name" "dist/PLEX-CATALOG-linux"
echo
echo "Build complete: dist/PLEX-CATALOG-linux  (always the latest build)"
echo "                dist/$name"
