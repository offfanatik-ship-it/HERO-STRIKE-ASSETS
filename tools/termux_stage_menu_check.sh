#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

REPO_DIR="$HOME/HERO-STRIKE-ASSETS"
if [ ! -d "$REPO_DIR/.git" ]; then
  echo "Repository not found: $REPO_DIR"
  echo "Clone it first with: git clone https://github.com/offfanatik-ship-it/HERO-STRIKE-ASSETS.git"
  exit 1
fi

cd "$REPO_DIR"
git pull --ff-only origin main
python tools/validate_godot_project.py

echo
echo "=== Required menu/export files ==="
for file in \
  GodotProject/MainMenu.gd \
  GodotProject/MainMenu.tscn \
  GodotProject/Settings.gd \
  GodotProject/export_presets.cfg \
  GodotProject/UI/Backgrounds/menu_bg_raw.png \
  .github/workflows/godot-validation.yml \
  .github/workflows/godot-build.yml; do
  test -s "$file"
  echo "[OK] $file"
done

echo
echo "=== Git status ==="
git status --short
echo "HEAD: $(git rev-parse HEAD)"
echo "REMOTE: $(git ls-remote origin refs/heads/main | cut -f1)"
echo
echo "STAGE MENU SYNC AND STATIC CHECK PASSED."
echo "APK/Web builds run in GitHub Actions; download them from the workflow Artifacts."
