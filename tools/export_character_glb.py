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


def operator_properties(operator):
    return {item.identifier for item in operator.get_rna_type().properties}


def import_fbx(source: Path) -> None:
    # Blender 5 ships a new C++/ufbx importer. Prefer it: the legacy Python
    # importer in the Ubuntu Blender 5.0.1 package can raise
    # AttributeError: 'ImportFBX' object has no attribute 'files'.
    if hasattr(bpy.ops.wm, "fbx_import"):
        operator = bpy.ops.wm.fbx_import
        properties = operator_properties(operator)
        requested = {
            "filepath": str(source),
            "use_anim": True,
            "ignore_leaf_bones": False,
            "validate_meshes": True,
            "use_custom_normals": True,
            "use_custom_props": True,
        }
        options = {key: value for key, value in requested.items() if key in properties}
        result = operator(**options)
        if "FINISHED" not in result:
            raise RuntimeError(f"Blender 5 FBX importer did not finish for {source}: {result}")
        print(f"FBX_IMPORTER=wm.fbx_import source={source} result={sorted(result)}", flush=True)
        return

    # Compatibility path for Blender versions without the newer C++ importer.
    operator = bpy.ops.import_scene.fbx
    properties = operator_properties(operator)
    requested = {
        "filepath": str(source),
        "directory": str(source.parent) + "/",
        "files": [{"name": source.name}],
        "use_anim": True,
        "ignore_leaf_bones": False,
    }
    options = {key: value for key, value in requested.items() if key in properties}
    result = operator(**options)
    if "FINISHED" not in result:
        raise RuntimeError(f"Legacy FBX importer did not finish for {source}: {result}")
    print(f"FBX_IMPORTER=import_scene.fbx source={source} result={sorted(result)}", flush=True)


if args.input is not None:
    source = args.input.resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Character source file does not exist: {source}")
    suffix = source.suffix.lower()
    if suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(source))
    else:
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        if suffix == ".fbx":
            import_fbx(source)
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

    imported_meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    imported_rigs = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    if not imported_meshes:
        raise RuntimeError(f"No mesh geometry was imported from {source}")
    print(
        f"IMPORTED_SCENE_CHECK=PASS source={source.name} "
        f"meshes={len(imported_meshes)} armatures={len(imported_rigs)}",
        flush=True,
    )

args.output.parent.mkdir(parents=True, exist_ok=True)
try:
    bpy.ops.file.pack_all()
except Exception as exc:
    print(f"WARN: could not pack all source images: {exc}", flush=True)

export_operator = bpy.ops.export_scene.gltf
export_properties = operator_properties(export_operator)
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
result = export_operator(**export_options)
if "FINISHED" not in result:
    raise RuntimeError(f"Blender GLB exporter did not finish: {result}")
if not args.output.is_file() or args.output.stat().st_size <= 4:
    raise RuntimeError(f"Blender did not produce a GLB: {args.output}")
with args.output.open("rb") as stream:
    if stream.read(4) != b"glTF":
        raise RuntimeError(f"Blender output has an invalid GLB header: {args.output}")
print(f"BLENDER_GLB_EXPORT_PASS={args.output} bytes={args.output.stat().st_size}", flush=True)
