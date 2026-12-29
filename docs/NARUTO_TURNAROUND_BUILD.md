# Naruto turnaround-derived character build

Headless Blender 4.x source builder for a custom lofted/swept mesh, humanoid armature, twelve named actions, and five camera renders. It creates mesh geometry directly and does not instantiate sphere/cube/cone/cylinder primitives.

Build:
```bash
blender --background --python tools/build_naruto_from_turnaround.py -- --out build/Naruto.glb --renders build/renders
```

Actions: Idle, Walk, Run, Jump, Landing, Attack, Combo, Special, Block, Dodge, Hit, Death. Character faces -Y in Blender; export uses glTF Y-up.

Important: this is a procedural first-pass source build, not a confirmed final match. The supplied turnaround must be visually compared against Blender renders, deformation tested, and GLB imported in Godot 4.8 before production approval.