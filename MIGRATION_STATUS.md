# Repository consolidation status

Date: 2026-12-26

## Canonical repository
`offfanatik-ship-it/HERO-STRIKE-ASSETS` is now the sole canonical repository for active HERO STRIKE 5v5 development.

## Completed in this migration
- Copied the Godot project configuration, main scene, gameplay scripts and Android export preset from `HERO-STRIKE-5V5/game/` into `GodotProject/`.
- Connected `GodotProject/assets/` to the repository's existing `assets/` tree. This reuses the tracked files rather than duplicating large binaries.
- Updated the root README to declare Godot as the active engine and this repository as the source of truth.
- Preserved the former Unity prototype as historical material; it is not the active project.
- Preserved the source repository and its history; no source repository or asset files were deleted.

## Still requires validation or conversion
- A clean Godot 4.3 import and Android APK export have not yet been run after consolidation.
- The Golden Pavilion / Imperial China Village material currently present in Unity-specific folders is not yet a Godot-ready scene. Keep the originals intact while converting compatible meshes, materials, textures and scene layout to GLB/glTF and Godot resources.
- Check every imported asset's license and confirm LFS-backed files are actually present before release.
- The previous source repository contains placeholder-sized ZIP/LFS pointer files for some packages; do not treat those pointers as complete asset archives.

## Source repository
The former `offfanatik-ship-it/HERO-STRIKE-5V5` repository is retained as a read-only migration source for now. New active work belongs in this repository only.
