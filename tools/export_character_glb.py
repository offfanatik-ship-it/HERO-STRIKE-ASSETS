#!/usr/bin/env python3
"""Import source character assets and export a rig/animation-preserving GLB in CI."""
import argparse
from pathlib import Path
import sys
import bpy

parser = argparse.ArgumentParser()
parser.add_argument("--input", type=Path)
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

if args.input is not None:
    source = args.input.resolve()
    suffix = source.suffix.lower()
    if suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(source))
    else:
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        if suffix == ".fbx":
            operator = bpy.ops.import_scene.fbx
            properties = {item.identifier for item in operator.get_rna_type().properties}
            options = {"filepath": str(source)}
            if "use_anim" in properties:
                options["use_anim"] = True
            if "ignore_leaf_bones" in properties:
                options["ignore_leaf_bones"] = False
            operator(**options)
        elif suffix == ".obj":
            if hasattr(bpy.ops.wm, "obj_import"):
                bpy.ops.wm.obj_import(filepath=str(source))
            else:
                bpy.ops.import_scene.obj(filepath=str(source))
        elif suffix == ".dae":
            bpy.ops.wm.collada_import(filepath=str(source))
        elif suffix == ".gltf":
            bpy.ops.import_scene.gltf(filepath=str(source))
        else:
            raise RuntimeError(f"Unsupported source format: {suffix}")

args.output.parent.mkdir(parents=True, exist_ok=True)
try:
    bpy.ops.file.pack_all()
except Exception as exc:
    print(f"WARN: could not pack all source images: {exc}", flush=True)
export_operator = bpy.ops.export_scene.gltf
export_properties = {item.identifier for item in export_operator.get_rna_type().properties}
export_options = {"filepath": str(args.output.resolve()), "export_format": "GLB"}
for key, value in {
    "export_skins": True,
    "export_animations": True,
    "export_materials": "EXPORT",
    "export_image_format": "AUTO",
    "export_apply": True,
}.items():
    if key in export_properties:
        export_options[key] = value
export_operator(**export_options)
if not args.output.is_file() or args.output.stat().st_size <= 4:
    raise RuntimeError(f"Blender did not produce a GLB: {args.output}")
with args.output.open("rb") as stream:
    if stream.read(4) != b"glTF":
        raise RuntimeError(f"Blender output has an invalid GLB header: {args.output}")
print(f"BLENDER_GLB_EXPORT_PASS={args.output} bytes={args.output.stat().st_size}", flush=True)
