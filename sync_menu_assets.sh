#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

REPO="$HOME/HERO-STRIKE-ASSETS"
cd "$REPO"

if [ "$(git branch --show-current)" != "main" ]; then
    echo "ERROR: Switch to main before syncing."
    exit 1
fi

git lfs install
git pull --ff-only origin main
git lfs pull origin main

SOURCE="UI/Backgrounds/menu_bg_raw.png"
DEST="GodotProject/UI/Backgrounds/menu_bg_raw.png"

if [ ! -f "$SOURCE" ]; then
    echo "ERROR: Source background is missing."
    exit 1
fi

MAGIC="$(od -An -tx1 -N8 "$SOURCE" | tr -d ' \n')"
if [ "$MAGIC" != "89504e470d0a1a0a" ]; then
    echo "ERROR: Source is not a valid PNG."
    exit 1
fi

mkdir -p "$(dirname "$DEST")"
cp "$SOURCE" "$DEST"

echo "Menu background synchronized:"
ls -lh "$DEST"
