#!/usr/bin/env python3
"""Build LOW/MEDIUM/ULTRA GLB variants while preserving rigs and animation tracks."""
import json
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "GodotProject"
SOURCES = {
    "saitama": PROJECT / "Assets/Characters/Incoming/saitama_one_punch_man_-_revised.glb",
    "yuji": PROJECT / "Assets/Characters/Incoming/yuji_itadori.glb",
    "meliodas": PROJECT / "Assets/Characters/Incoming/seven_deadly_sins_meliodas_rig.glb",
    "gabimaru": PROJECT / "Assets/Characters/Incoming/gabimaru_3d.glb",
    "ichigo": PROJECT / "Assets/Characters/Incoming/ichigo_kurosaki.glb",
    "albedo": PROJECT / "Assets/Characters/Imported/albedo.glb",
    "naruto": PROJECT / "Assets/Characters/Imported/naruto.glb",
}
OUTPUT = PROJECT / "Assets/Characters/Variants"
TIERS = {"low": (0.35, 512), "medium": (0.65, 1024), "ultra": (1.0, 0)}
report = []

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def import_glb(path: Path):
    bpy.ops.import_scene.gltf(filepath=str(path))

def resize_textures(max_dim: int):
    if max_dim <= 0:
        return
    for image in list(bpy.data.images):
        if image.source != "FILE":
            continue
        width, height = image.size
        if width <= 0 or height <= 0 or max(width, height) <= max_dim:
            continue
        scale = max_dim / max(width, height)
        image.scale(max(1, int(width * scale)), max(1, int(height * scale)))

def model_stats():
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    rigs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    actions = list(bpy.data.actions)
    return {
        "mesh_objects": len(meshes),
        "triangles": sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes),
        "armatures": len(rigs),
        "bones": sum(len(a.data.bones) for a in rigs),
        "actions": len(actions),
        "action_names": [a.name for a in actions],
        "shape_key_meshes": sum(1 for o in meshes if o.data.shape_keys is not None),
    }

def simplify_meshes(ratio: float):
    if ratio >= 0.999:
        return []
    skipped = []
    for obj in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        if obj.data.shape_keys is not None:
            skipped.append(obj.name + ": shape keys retained without decimation")
            continue
        modifier = obj.modifiers.new(name="HS_LOD_Decimate", type="DECIMATE")
        modifier.ratio = ratio
        modifier.use_collapse_triangulate = True
        # Put decimation before armature deformation so skinning remains intact.
        if len(obj.modifiers) > 1:
            obj.modifiers.move(len(obj.modifiers) - 1, 0)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        obj.select_set(False)
    return skipped

for character, source in SOURCES.items():
    if not source.is_file():
        raise RuntimeError(f"Missing source model: {source}")
    for tier, (ratio, texture_limit) in TIERS.items():
        reset_scene()
        import_glb(source)
        before = model_stats()
        if before["mesh_objects"] == 0:
            raise RuntimeError(f"{character}: source has no mesh objects")
        if before["armatures"] == 0:
            raise RuntimeError(f"{character}: source has no armature; cannot be a rigged playable fighter")
        skipped = simplify_meshes(ratio)
        resize_textures(texture_limit)
        after = model_stats()
        destination = OUTPUT / character / f"{tier}.glb"
        destination.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=str(destination),
            export_format="GLB",
            export_apply=True,
            export_animations=True,
            export_skins=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
            export_yup=True,
        )
        if not destination.is_file() or destination.stat().st_size < 1024:
            raise RuntimeError(f"{character}/{tier}: GLB export failed")
        report.append({
            "character": character,
            "tier": tier,
            "source": str(source.relative_to(ROOT)),
            "output": str(destination.relative_to(ROOT)),
            "bytes": destination.stat().st_size,
            "before": before,
            "after": after,
            "decimation_notes": skipped,
        })

report_path = OUTPUT / "variants-report.json"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if len(report) != 21:
    raise SystemExit(f"Expected 21 variants for seven characters, generated {len(report)}")
