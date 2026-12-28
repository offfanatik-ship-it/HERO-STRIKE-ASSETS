#!/usr/bin/env python3
"""Convert extracted FBX anime characters to GLB and record rig/animation data."""
import argparse, json, sys
from pathlib import Path
import bpy

parser = argparse.ArgumentParser()
parser.add_argument("--input-root", required=True)
parser.add_argument("--output-root", required=True)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
args = parser.parse_args(argv)
input_root = Path(args.input_root).resolve()
output_root = Path(args.output_root).resolve()
output_root.mkdir(parents=True, exist_ok=True)
report = []

for fbx in sorted(input_root.glob("*/*.fbx")):
    character = fbx.parent.name
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_image_search=True)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    actions = list(bpy.data.actions)
    bone_count = sum(len(a.data.bones) for a in armatures)
    if not meshes:
        raise RuntimeError(f"{character}: imported FBX contains no mesh objects")
    output = output_root / f"{character.lower()}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(output),
        export_format="GLB",
        export_apply=True,
        export_animations=True,
        export_skins=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_yup=True,
    )
    if not output.is_file() or output.stat().st_size < 1024:
        raise RuntimeError(f"{character}: GLB export failed or produced an empty file")
    print(f"CONVERTED_MODEL {character}: {output.resolve()} bytes={output.stat().st_size} exists={output.is_file()}")
    report.append({
        "character": character,
        "source": str(fbx),
        "output": str(output),
        "bytes": output.stat().st_size,
        "meshes": len(meshes),
        "armatures": len(armatures),
        "bones": bone_count,
        "actions": len(actions),
        "action_names": [a.name for a in actions],
    })

report_path = output_root / "conversion-report.json"
report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
if len(report) != 2:
    raise SystemExit(f"Expected 2 FBX characters (Naruto and Albedo), converted {len(report)}")
