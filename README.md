# HERO STRIKE 5V5 — Shared Game Assets

This repository stores real 3D assets used by the Android build. The build workflow copies `assets/` into the Godot project before APK export, so included files can be packaged offline inside the APK (no runtime download is required).

## Current 3D files

- `assets/characters/shadow_base_soldier.glb` — CC0 stylized humanoid soldier base model. This is a starting mesh for the Shadow skin, not yet a finished Shadow-specific character.
- `assets/maps/building-type-a.glb` through `building-type-d.glb` — four Kenney City Kit building models.
- `assets/maps/fence-1x4.glb`, `assets/maps/driveway-long.glb` — environment props.
- `assets/textures/kenney-city-colormap.png` — Kenney texture atlas.

## License and sources

The listed models and texture are CC0 / public-domain assets. Original sources and license copies:
- Quaternius/Kenney character model via [Shooter Asset Library](https://github.com/Touhid-HZ/shooter-asset-library), license copy: `licenses/SHOOTER-ASSET-LIBRARY-LICENSE.txt`.
- Kenney City Kit Suburban via [FPS Buildings Environment Kit](https://github.com/petroulacl/fps-buildings-env-kit), license copy: `licenses/KENNEY-CITY-KIT-LICENSE.txt`.

See `asset-manifest.json` for file-level source metadata.

## Important status

The files are now stored here as real GLB/PNG binaries. Storing assets in this repository does not by itself place them into a playable scene: the Godot scene still needs to instantiate the buildings and character, set materials/collisions, and wire up player movement and camera. The APK build workflow copies the files into the project; gameplay integration must be tested separately.
