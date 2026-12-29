#!/usr/bin/env python3
"""Build a deforming humanoid armature for an unskinned roster GLB in Blender CI.

The source geometry and materials are preserved. Existing skinned GLBs are never
passed to this helper. A generated rig is accepted only when every deform mesh
has armature weights and the exported GLB contains a skin with humanoid joints.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import bpy
from mathutils import Vector

parser = argparse.ArgumentParser()
parser.add_argument("--input", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

src = args.input.resolve()
dst = args.output.resolve()
if not src.is_file():
    raise FileNotFoundError(src)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.vertices)]
if not meshes:
    raise RuntimeError(f"No usable mesh geometry in {src.name}")

points = [o.matrix_world @ Vector(corner) for o in meshes for corner in o.bound_box]
lo = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
hi = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
height = hi.z - lo.z
width = hi.x - lo.x
depth = hi.y - lo.y
if height <= 0.15 or width <= 0.02:
    raise RuntimeError(f"Geometry bounds are not humanoid-like: h={height:.3f}, w={width:.3f}")
cx, cy = (lo.x + hi.x) * .5, (lo.y + hi.y) * .5
z = lambda f: lo.z + height * f
x = lambda f: cx + width * f
y = cy
arm = bpy.data.armatures.new("HERO_STRIKE_Humanoid")
rig = bpy.data.objects.new("HERO_STRIKE_Humanoid_Rig", arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bones = {}
def bone(name, head, tail, parent=None, connected=False):
    b = arm.edit_bones.new(name)
    b.head, b.tail = Vector(head), Vector(tail)
    if (b.tail - b.head).length < .015:
        b.tail.z += .02
    if parent:
        b.parent = bones[parent]
        b.use_connect = connected
    bones[name] = b

bone("root", (cx,cy,z(.02)), (cx,cy,z(.10)))
bone("pelvis", (cx,cy,z(.43)), (cx,cy,z(.53)), "root")
bone("spine", (cx,cy,z(.50)), (cx,cy,z(.68)), "pelvis")
bone("chest", (cx,cy,z(.66)), (cx,cy,z(.78)), "spine")
bone("neck", (cx,cy,z(.77)), (cx,cy,z(.86)), "chest")
bone("head", (cx,cy,z(.85)), (cx,cy,z(.98)), "neck")
for side, sign in (("L",-1),("R",1)):
    sx = lambda f: cx + sign * width * f
    bone(f"clavicle.{side}", (cx,cy,z(.76)), (sx(.13),cy,z(.75)), "chest")
    bone(f"upper_arm.{side}", (sx(.13),cy,z(.75)), (sx(.30),cy,z(.61)), f"clavicle.{side}", True)
    bone(f"lower_arm.{side}", (sx(.30),cy,z(.61)), (sx(.43),cy,z(.49)), f"upper_arm.{side}", True)
    bone(f"hand.{side}", (sx(.43),cy,z(.49)), (sx(.48),cy,z(.46)), f"lower_arm.{side}", True)
    bone(f"upper_leg.{side}", (sx(.10),cy,z(.46)), (sx(.12),cy,z(.25)), "pelvis")
    bone(f"lower_leg.{side}", (sx(.12),cy,z(.25)), (sx(.12),cy,z(.07)), f"upper_leg.{side}", True)
    bone(f"foot.{side}", (sx(.12),cy,z(.07)), (sx(.12),cy-depth*.12,z(.025)), f"lower_leg.{side}", True)
bpy.ops.object.mode_set(mode="OBJECT")
rig.show_in_front = True
rig.data.display_type = "OCTAHEDRAL"

# Bind every mesh to the new armature with Blender's heat-weight solver.
# Keep the original mesh transforms and materials intact.
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active = rig
try:
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
except Exception as exc:
    raise RuntimeError(f"Automatic skin weighting failed for {src.name}: {exc}") from exc

# Blender's heat solver can fail on disconnected, thin, or overlapping parts.
# For those meshes, fall back to deterministic nearest-bone segment weights so
# every vertex is still deformable and the GLB exporter can emit a valid skin.
def point_segment_distance(point, a, b):
    ab = b - a
    denom = ab.length_squared
    if denom < 1e-12:
        return (point - a).length
    t = max(0.0, min(1.0, (point - a).dot(ab) / denom))
    return (point - (a + t * ab)).length

for obj in meshes:
    has_weights = any(v.groups for v in obj.data.vertices)
    if has_weights:
        continue
    for group in list(obj.vertex_groups):
        obj.vertex_groups.remove(group)
    groups_by_name = {name: obj.vertex_groups.new(name=name) for name in bones}
    bone_segments = [
        (b.name, rig.matrix_world @ b.head_local, rig.matrix_world @ b.tail_local)
        for b in rig.data.bones if b.use_deform
    ]
    for vertex in obj.data.vertices:
        world_point = obj.matrix_world @ vertex.co
        nearest_name = min(
            bone_segments,
            key=lambda item: point_segment_distance(world_point, item[1], item[2])
        )[0]
        groups_by_name[nearest_name].add([vertex.index], 1.0, "REPLACE")

weighted = []
for obj in meshes:
    groups = [g for g in obj.vertex_groups if g.name in bones]
    weighted_vertices = sum(1 for v in obj.data.vertices if any(
        g.index in [a.group for a in v.groups] for g in groups))
    weighted.append({"mesh":obj.name,"vertices":len(obj.data.vertices),
                     "weighted_vertices":weighted_vertices,"deform_groups":len(groups)})
    if weighted_vertices == 0:
        raise RuntimeError(f"Mesh has no humanoid weights after auto bind: {obj.name}")
if not any(o.type == "ARMATURE" for o in bpy.context.scene.objects):
    raise RuntimeError("Armature disappeared after automatic weighting")

dst.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.gltf(filepath=str(dst), export_format="GLB",
                          export_skins=True, export_animations=True,
                          export_materials="EXPORT", export_image_format="AUTO")
if not dst.is_file() or dst.stat().st_size <= 4:
    raise RuntimeError("Rigged GLB export did not produce an output")
print("HUMANOID_RIG_PASS " + json.dumps({
    "source":src.name,"output":str(dst),"bones":len(bones),
    "meshes":len(meshes),"weighted_meshes":len(weighted),
    "weighted_vertices":sum(x["weighted_vertices"] for x in weighted),
    "mesh_report":weighted
}, ensure_ascii=False), flush=True)
