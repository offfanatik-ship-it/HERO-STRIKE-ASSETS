# HERO STRIKE 5v5 — canonical project repository

**This repository is the single source of truth for HERO STRIKE 5v5.**

## Engine and project
- Engine: **Godot 4.3**
- Main Android project: [GodotProject/](GodotProject/)
- Android package: `com.herostrike.game`
- Android export preset: `GodotProject/export_presets.cfg`

## Shared assets
The shared asset library remains in [assets/](assets/). The Godot project exposes the same files at `GodotProject/assets/` so scenes and scripts can load them using `res://assets/...`. Keep maps, character models, textures, UI backgrounds, audio and effects in this repository only.

## Project rules
- Do not use Unity for active development.
- Do not make `HERO-STRIKE-5V5` a runtime or asset dependency.
- Keep source scenes, scripts, build workflows and all game assets in this repository.
- Preserve original asset licenses in [licenses/](licenses/).
- The old Unity prototype under `UnityProject/` is retained temporarily as historical material only; it is not the active game project.

## Migration note
The Godot source project has been copied into `GodotProject/`. The asset library is shared in-repository through a Git tree entry rather than duplicated, avoiding a second copy of large model and texture files. Verify Android export and scene imports before treating a new APK as release-ready.
