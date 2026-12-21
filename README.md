# HERO STRIKE 5V5 — Asset Repository

This repository is the source library for game resources used by the HERO STRIKE 5V5 Android project.

## Folders
- `assets/characters/` — character models, rigs and animations (starting with Shadow).
- `assets/maps/` — map meshes, props and environment textures (starting with Dust District).
- `assets/textures/` — materials and texture images.
- `assets/audio/` — music and sound effects.
- `assets/ui/` — menu, HUD and icon resources.
- `assets/fx/` — particles and visual effects.

## Build integration
The Android GitHub Actions workflow checks out this repository and copies `assets/` into the Godot project before import/export. Godot then packs referenced project resources into the APK. Runtime downloads are not required.

Only add assets that you own or are licensed to use. Prefer optimized glTF/GLB for 3D models, PNG/WebP for images, and OGG for audio. Avoid committing secrets or Firebase configuration here.
