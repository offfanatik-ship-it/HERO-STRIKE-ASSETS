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

sync_png() {
    local source="$1"
    local destination="$2"

    if [ ! -f "$source" ]; then
        echo "ERROR: Source background is missing: $source"
        exit 1
    fi

    local magic
    magic="$(od -An -tx1 -N8 "$source" | tr -d ' \n')"
    if [ "$magic" != "89504e470d0a1a0a" ]; then
        echo "ERROR: $source is not a real PNG (possibly an unresolved Git LFS pointer)."
        exit 1
    fi

    mkdir -p "$(dirname "$destination")"
    cp "$source" "$destination"

    local copied_magic
    copied_magic="$(od -An -tx1 -N8 "$destination" | tr -d ' \n')"
    if [ "$copied_magic" != "$magic" ]; then
        echo "ERROR: Copy verification failed: $destination"
        exit 1
    fi

    echo "OK: $source -> $destination"
    ls -lh "$destination"
}

sync_png "UI/Backgrounds/menu_bg_raw.png" "GodotProject/UI/Backgrounds/menu_bg_raw.png"
sync_png "UI/Backgrounds/menu_bg_final.png" "GodotProject/UI/Backgrounds/menu_bg_final.png"

echo
echo "Both menu backgrounds are synchronized and verified."
