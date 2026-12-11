#!/usr/bin/env bash
# Runs the newest PLEX CATALOG_v*-L.py from this folder.
cd "$(dirname "$0")" || exit 1
script=$(ls -1 "PLEX CATALOG_v"*"-L.py" 2>/dev/null | sort -V | tail -n 1)
[ -z "$script" ] && { echo "No PLEX CATALOG_v*-L.py found here."; exit 1; }
exec python3 "$script"
