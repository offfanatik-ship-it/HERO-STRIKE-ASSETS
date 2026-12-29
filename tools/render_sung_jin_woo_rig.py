#!/usr/bin/env python3
"""Render Sung Jin-Woo mesh and imported armature overlays for spatial rig review."""
import argparse, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=args.target)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("RigReviewWorld")
    scene.render.resolution_x = 900
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.world.color = (0.055, 0.055, 0.055)

    meshes = [o for o in scene.objects if o.type == "MESH"]
    armatures = [o for o in scene.objects if o.type == "ARMATURE"]
    if not meshes:
        raise RuntimeError("No mesh objects imported from Sung Jin-Woo GLB")

    points = [o.matrix_world @ Vector(corner) for o in meshes for corner in o.bound_box]
    minimum = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    maximum = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    center = (minimum + maximum) * 0.5
    radius = max((maximum - minimum).length * 0.5, 1.0)

    bone_material = bpy.data.materials.new("RigOverlayMaterial")
    bone_material.diffuse_color = (0.05, 0.95, 0.95, 1.0)
    bone_material.use_nodes = True
    bone_material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.85, 0.95, 1.0)
    bone_material.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.01, 0.55, 0.75, 1.0)
    bone_material.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.8

    armature_report = []
    for arm_index, arm in enumerate(armatures):
        bone_records = []
        curve = bpy.data.curves.new(f"RigOverlay_{arm_index}", "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = max(radius * 0.0025, 0.003)
        curve.bevel_resolution = 2
        for bone in arm.data.bones:
            head = arm.matrix_world @ bone.head_local
            tail = arm.matrix_world @ bone.tail_local
            spline = curve.splines.new("POLY")
            spline.points.add(1)
            spline.points[0].co = (head.x, head.y, head.z, 1.0)
            spline.points[1].co = (tail.x, tail.y, tail.z, 1.0)
            bone_records.append({
                "name": bone.name,
                "parent": bone.parent.name if bone.parent else None,
                "head_world": list(head),
                "tail_world": list(tail),
                "length": bone.length,
            })
        overlay = bpy.data.objects.new(f"RigOverlay_{arm_index}_{arm.name}", curve)
        scene.collection.objects.link(overlay)
        overlay.data.materials.append(bone_material)
        armature_report.append({
            "name": arm.name,
            "bone_count": len(arm.data.bones),
            "bones": bone_records,
            "bound_meshes": [
                o.name for o in meshes
                if any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers)
            ],
        })

    light_data = bpy.data.lights.new("KeyLight", type="AREA")
    light_data.energy = 1800
    light_data.shape = "DISK"
    light_data.size = radius * 1.5
    light = bpy.data.objects.new("KeyLight", light_data)
    scene.collection.objects.link(light)
    light.location = center + Vector((radius * 1.2, -radius * 1.8, radius * 1.5))
    light.rotation_euler = (center - light.location).to_track_quat("-Z", "Y").to_euler()

    fill_data = bpy.data.lights.new("FillLight", type="AREA")
    fill_data.energy = 900
    fill_data.size = radius
    fill = bpy.data.objects.new("FillLight", fill_data)
    scene.collection.objects.link(fill)
    fill.location = center + Vector((-radius * 1.4, radius * 1.1, radius * 0.8))
    fill.rotation_euler = (center - fill.location).to_track_quat("-Z", "Y").to_euler()

    camera_data = bpy.data.cameras.new("RigReviewCamera")
    camera = bpy.data.objects.new("RigReviewCamera", camera_data)
    scene.collection.objects.link(camera)
    camera_data.lens = 55
    scene.camera = camera

    views = {
        "front": Vector((0.0, -1.0, 0.0)),
        "back": Vector((0.0, 1.0, 0.0)),
        "side": Vector((1.0, 0.0, 0.0)),
    }
    for name, direction in views.items():
        camera.location = center + direction * radius * 3.2 + Vector((0.0, 0.0, radius * 0.12))
        camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / f"sung-jin-woo-{name}.png")
        bpy.ops.render.render(write_still=True)

    report = {
        "mesh_count": len(meshes),
        "armature_count": len(armatures),
        "mesh_names": [o.name for o in meshes],
        "world_mesh_bounds": {"min": list(minimum), "max": list(maximum)},
        "armatures": armature_report,
    }
    (out / "sung-jin-woo-blender-rig-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"mesh_count": len(meshes), "armature_count": len(armatures), "armatures": [{"name": a["name"], "bones": a["bone_count"], "meshes": len(a["bound_meshes"])} for a in armature_report]}, indent=2))
    print("SUNG_JIN_WOO_BLENDER_RIG_RENDERS_OK")


if __name__ == "__main__":
    main()
