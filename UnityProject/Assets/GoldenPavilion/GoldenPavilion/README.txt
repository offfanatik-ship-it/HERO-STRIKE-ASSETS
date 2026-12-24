Golden Pavilion (Kinkaku-ji) 3D Scene
======================================

Requirements
- Unity 2022.3 or newer with the Universal Render Pipeline (URP 14+).
- Assign Assets/GoldenPavilion/Settings/URP.asset in
  Project Settings > Graphics (and Quality) if your project has no URP asset yet.
- Use Linear color space (Project Settings > Player > Other Settings).

Scenes (Assets/GoldenPavilion/Scenes)
- GoldenPavilion.unity            realistic, summer
- GoldenPavilion_Snow.unity       realistic, snow (falling snow plays in Play mode / Game view)
- GoldenPavilion_LowPoly.unity    low poly, flat colours
- GoldenPavilion_LowPoly_Snow.unity  low poly, snow

Models (Assets/GoldenPavilion/Models)
- Scene.fbx / SceneLowPoly.fbx    hall, pond, terrain, rocks, trees, cameras, sun
- Snow.fbx / SnowLowPoly.fbx      snow cover meshes that sit on top of the matching scene

Water
- GP_Water shader + GP_PlanarReflection component (on the water object) give the mirror reflection.

Notes
- No people are included.
- Building layout follows public descriptions of the hall as rebuilt in 1955
  (Japanese Wikipedia "Rokuon-ji"). Bay widths, storey heights and the pond outline
  are estimates, not measured drawings.
- The roof phoenix is an original design, not a copy of the current ornament.
- Not affiliated with or endorsed by Rokuon-ji temple.
- Textures and skies: Poly Haven (CC0). Leaf, gold leaf, shingle and snow textures are procedurally generated.
