#!/usr/bin/env python3
"""Build LOW/MEDIUM/ULTRA GLB variants while preserving rigs and animation tracks."""
import json
from pathlib import Path
import bpy
from mathutils import Vector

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

def generate_basic_humanoid_rig():
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and "platform" not in o.name.lower()]
    if not meshes:
        raise RuntimeError("No character meshes for rigging")
    points = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    z0, z1 = min(p.z for p in points), max(p.z for p in points)
    x0, x1 = min(p.x for p in points), max(p.x for p in points)
    cx = (x0 + x1) * 0.5
    cy = sum(p.y for p in points) / len(points)
    h = max(z1 - z0, 0.5)
    w = max(x1 - x0, h * 0.25)
    z = lambda f: z0 + h * f
    arm_data = bpy.data.armatures.new("HS_HumanoidRig")
    rig = bpy.data.objects.new("HS_HumanoidRig", arm_data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    specs = {
        "root": ((cx, cy, z0), (cx, cy, z(.50)), None),
        "hips": ((cx, cy, z(.50)), (cx, cy, z(.58)), "root"),
        "spine": ((cx, cy, z(.58)), (cx, cy, z(.68)), "hips"),
        "chest": ((cx, cy, z(.68)), (cx, cy, z(.77)), "spine"),
        "neck": ((cx, cy, z(.77)), (cx, cy, z(.85)), "chest"),
        "head": ((cx, cy, z(.85)), (cx, cy, z(.98)), "neck"),
    }
    for side, sign in (("L", 1), ("R", -1)):
        sx, ex, wx, hx = (cx + sign * w * k for k in (.18, .32, .43, .48))
        hipx = cx + sign * w * .09
        specs.update({
            "upper_arm." + side: ((sx, cy, z(.75)), (ex, cy, z(.68)), "chest"),
            "forearm." + side: ((ex, cy, z(.68)), (wx, cy, z(.61)), "upper_arm." + side),
            "hand." + side: ((wx, cy, z(.61)), (hx, cy, z(.59)), "forearm." + side),
            "thigh." + side: ((hipx, cy, z(.50)), (hipx, cy, z(.29)), "hips"),
            "shin." + side: ((hipx, cy, z(.29)), (hipx, cy, z(.055)), "thigh." + side),
            "foot." + side: ((hipx, cy, z(.055)), (hipx, cy - h*.08, z(.025)), "shin." + side),
        })
    bones = {}
    for name, (head, tail, parent) in specs.items():
        bone = arm_data.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        bones[name] = bone
    for name, (_, _, parent) in specs.items():
        if parent:
            bones[name].parent = bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    for mesh in meshes:
        mesh.select_set(True)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    rig.animation_data_create()
    actions = {
        "HS_Idle": {"chest": [(1, 0.0), (12, .02), (24, 0.0)]},
        "HS_Run": {
            "upper_arm.L": [(1, -.5), (7, .5), (13, -.5), (19, .5), (25, -.5)],
            "upper_arm.R": [(1, .5), (7, -.5), (13, .5), (19, -.5), (25, .5)],
            "thigh.L": [(1, .6), (7, -.6), (13, .6), (19, -.6), (25, .6)],
            "thigh.R": [(1, -.6), (7, .6), (13, -.6), (19, .6), (25, -.6)],
        },
        "HS_Attack": {"upper_arm.R": [(1, 0.0), (8, -1.0), (14, .8), (20, 0.0)]},
    }
    for action_name, tracks in actions.items():
        action = bpy.data.actions.new(action_name)
        rig.animation_data.action = action
        for bone_name, keys in tracks.items():
            pose = rig.pose.bones.get(bone_name)
            if pose:
                pose.rotation_mode = "XYZ"
                for frame, angle in keys:
                    pose.rotation_euler[1] = angle
                    pose.keyframe_insert(data_path="rotation_euler", index=1, frame=frame, group=bone_name)
    bpy.context.scene.frame_end = 25

def _find_pose_bone(armature, terms, side=None):
    for bone in armature.pose.bones:
        name = bone.name.lower().replace(" ", "").replace("-", "_")
        if side and side not in name:
            continue
        if any(term in name for term in terms):
            return bone.name
    return None

def ensure_basic_animation_clips(armature):
    """Add three explicit NLA clips so every exported GLB has usable animation tracks."""
    armature.animation_data_create()
    animation_data = armature.animation_data
    # Remove earlier generated clips before rebuilding; preserve source-authored NLA tracks.
    for track in list(animation_data.nla_tracks):
        if track.name.startswith("HS_"):
            animation_data.nla_tracks.remove(track)
    if animation_data.action and animation_data.action.name.startswith("HS_"):
        animation_data.action = None

    names = [bone.name.lower().replace(" ", "").replace("-", "_") for bone in armature.pose.bones]
    original_names = [bone.name for bone in armature.pose.bones]
    def pick(predicate):
        for original, normalized in zip(original_names, names):
            if predicate(normalized):
                return original
        return None

    torso = pick(lambda n: any(x in n for x in ("spine", "chest", "torso", "upperbody", "body")))
    right_arm = pick(lambda n: ("right" in n or n.endswith((".r", "_r"))) and any(x in n for x in ("arm", "hand")))
    left_arm = pick(lambda n: ("left" in n or n.endswith((".l", "_l"))) and any(x in n for x in ("arm", "hand")))
    right_leg = pick(lambda n: ("right" in n or n.endswith((".r", "_r"))) and any(x in n for x in ("leg", "thigh", "calf")))
    left_leg = pick(lambda n: ("left" in n or n.endswith((".l", "_l"))) and any(x in n for x in ("leg", "thigh", "calf")))
    usable = [x for x in (torso, right_arm, left_arm, right_leg, left_leg) if x]
    if not usable:
        usable = original_names[1:min(6, len(original_names))]
    if not usable:
        raise RuntimeError(f"{armature.name}: no pose bones available for animation clips")
    torso = torso or usable[0]
    right_arm = right_arm or usable[min(1, len(usable)-1)]
    left_arm = left_arm or usable[min(2, len(usable)-1)]
    right_leg = right_leg or usable[min(3, len(usable)-1)]
    left_leg = left_leg or usable[min(4, len(usable)-1)]

    clips = {
        "HS_Idle": {torso: [(1, 0.0), (12, 0.025), (24, 0.0)]},
        "HS_Run": {
            right_arm: [(1, -0.45), (7, 0.45), (13, -0.45), (19, 0.45), (25, -0.45)],
            left_arm: [(1, 0.45), (7, -0.45), (13, 0.45), (19, -0.45), (25, 0.45)],
            right_leg: [(1, 0.55), (7, -0.55), (13, 0.55), (19, -0.55), (25, 0.55)],
            left_leg: [(1, -0.55), (7, 0.55), (13, -0.55), (19, 0.55), (25, -0.55)],
        },
        "HS_Attack": {
            right_arm: [(1, 0.0), (8, -1.0), (14, 0.65), (20, 0.0)],
            torso: [(1, 0.0), (8, 0.18), (14, -0.08), (20, 0.0)],
        },
    }

    for action_name, bone_tracks in clips.items():
        action = bpy.data.actions.new(action_name)
        animation_data.action = action
        for bone_name, keys in bone_tracks.items():
            pose = armature.pose.bones.get(bone_name)
            if pose is None:
                continue
            pose.rotation_mode = "XYZ"
            for frame, angle in keys:
                pose.rotation_euler[1] = angle
                pose.keyframe_insert(data_path="rotation_euler", index=1, frame=frame, group=bone_name)
        track = animation_data.nla_tracks.new()
        track.name = action_name
        strip = track.strips.new(action_name, 1, action)
        strip.blend_type = "REPLACE"
        strip.action_frame_start = 1.0
        strip.action_frame_end = 25.0
    animation_data.action = None
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, 25)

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
            generate_basic_humanoid_rig()
        rigged = model_stats()
        if rigged["armatures"] == 0 or rigged["bones"] < 15:
            raise RuntimeError(f"{character}: automatic humanoid rig generation failed")
        rig_objects = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
        if character == "naruto":
            # Preserve the 12 authored Naruto clips instead of replacing them with
            # the generic three-clip fallback used for unanimated source models.
            armature = rig_objects[0]
            armature.animation_data_create()
            animation_data = armature.animation_data
            for track in list(animation_data.nla_tracks):
                if track.name.startswith("HS_"):
                    animation_data.nla_tracks.remove(track)
            required = ["HS_Idle", "HS_Walk", "HS_Run", "HS_Jump", "HS_Landing",
                        "HS_Attack", "HS_Combo", "HS_Special", "HS_Block",
                        "HS_Dodge", "HS_Hit", "HS_Death"]
            for clip_name in required:
                action = bpy.data.actions.get(clip_name)
                if action is None:
                    raise RuntimeError(f"Naruto is missing required animation action: {clip_name}")
                track = animation_data.nla_tracks.new()
                track.name = clip_name
                strip = track.strips.new(clip_name, 1, action)
                strip.blend_type = "REPLACE"
                strip.action_frame_start = action.frame_range[0]
                strip.action_frame_end = action.frame_range[1]
            animation_data.action = None
        else:
            ensure_basic_animation_clips(rig_objects[0])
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
            export_nla_strips=True,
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
            "rig_generated": before["armatures"] == 0,
            "decimation_notes": skipped,
        })

report_path = OUTPUT / "variants-report.json"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if len(report) != 21:
    raise SystemExit(f"Expected 21 variants for seven characters, generated {len(report)}")
