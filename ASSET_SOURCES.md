# HERO STRIKE 5v5 — asset sourcing plan

This project targets Godot 4 and Android. Prefer GLB/glTF, small texture atlases, humanoid rigs that can be retargeted, and mobile-friendly polygon counts.

## Approved starting sources

| Need | Source | License / notes |
|---|---|---|
| Modular 3D props, buildings and environment kits | [Quaternius](https://quaternius.com/) | Check the license on each individual pack. The current Quaternius Asset License allows use and modification in games, including commercial games, but does not allow redistribution of the asset files as standalone assets. |
| Humanoid movement and combat animations | [Quaternius Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) | The pack page identifies this library as CC0 and says it supports Godot, Unity and Unreal through retargeting. |
| Additional low-poly props, UI and sound effects | [Kenney](https://kenney.nl/assets) | Kenney asset pages identify their assets as CC0; verify the license file included with each downloaded pack. |
| PBR materials and environment textures | [Poly Haven](https://polyhaven.com/) | CC0 assets; use selectively to keep Android memory and download size under control. |

## Integration rules

1. Download assets from the creator's official page or official repository only.
2. Keep the pack's license/readme in the project under `licenses/assets/` when available.
3. Record the exact pack name, source URL, license, and retrieval date before shipping.
4. Prefer GLB/glTF. Convert FBX/Blend assets only when needed and preserve attribution/license files.
5. Optimize meshes, texture sizes, materials and draw calls for Android; avoid importing entire packs.
6. Do not copy Counter-Strike maps or proprietary game files. Build original arenas with similar broad tactical readability and distinct themes.
7. Do not use ripped anime/game character models or imply official affiliation. Use original heroes with broad archetypes and original names/designs unless separate permission is obtained.

## Current implementation status

This file is an asset shortlist and licensing checklist, not a claim that external model packs have already been downloaded or integrated. The existing build still uses the procedural character/arena enhancements from `tools/enhance_game.py`. Asset imports must be validated in Godot and in an Android build before being described as complete.
