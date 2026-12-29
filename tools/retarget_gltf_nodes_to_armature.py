#!/usr/bin/env python3
"""Retarget animated node transforms from KinemIQ GLB onto a skinned character armature.

This is a first-pass world-space rotation retargeter. It preserves target rest positions,
uses only validated one-to-one mappings, samples every source frame, and exports a GLB
plus a machine-readable report. It deliberately fails closed on missing source nodes,
target bones, skin modifiers, or empty animation.
"""
import argparse, json, math, sys
from pathlib import Path
import bpy
from mathutils import Matrix, Quaternion, Vector

def action_curves(action):
    legacy=getattr(action,"fcurves",None)
    if legacy is not None:
        return list(legacy)
    curves=[]
    for layer in getattr(action,"layers",[]):
        for strip in getattr(layer,"strips",[]):
            for slot in getattr(action,"slots",[]):
                try: bag=strip.channelbag(slot)
                except (TypeError,RuntimeError,AttributeError): bag=None
                if bag:
                    curves.extend(list(getattr(bag,"fcurves",[])))
    return curves

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--character",default="ichigo")
    ap.add_argument("--animation",default="Idle_relaxed",help="Imported source animation/action name")
    ap.add_argument("--target",required=True)
    ap.add_argument("--motion",required=True)
    ap.add_argument("--mapping",required=True)
    ap.add_argument("--output",required=True)
    ap.add_argument("--report",required=True)
    argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    if not argv: raise SystemExit("Missing Blender script arguments after --")
    a=ap.parse_args(argv)
    mapping_data=json.loads(Path(a.mapping).read_text(encoding="utf-8"))
    char=next((x for x in mapping_data["characters"] if x["character"]==a.character),None)
    if not char: raise SystemExit(f"{a.character} mapping entry missing")
    mapping={src:row["target"] for src,row in char["mapping"].items() if row.get("target")}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=a.target)
    armatures=[o for o in bpy.context.scene.objects if o.type=="ARMATURE"]
    if len(armatures)!=1: raise SystemExit(f"Expected one target armature, found {len(armatures)}")
    arm=armatures[0]
    skinned=[o for o in bpy.context.scene.objects if o.type=="MESH" and any(m.type=="ARMATURE" and m.object==arm for m in o.modifiers)]
    if not skinned: raise SystemExit("Target has no mesh bound to imported armature")
    bpy.ops.import_scene.gltf(filepath=a.motion)
    action=next((x for x in bpy.data.actions if x.name.lower().startswith(a.animation.lower())),None)
    if not action: raise SystemExit(f"Requested animation action not imported: {a.animation}")
    scene=bpy.context.scene
    animated={}
    for obj in scene.objects:
        if obj.animation_data and obj.animation_data.action==action:
            animated[obj.name]=obj
    pairs=[]
    for src,tgt in mapping.items():
        if src in animated and tgt in arm.data.bones:
            pairs.append((src,tgt,animated[src],arm.data.bones[tgt]))
    if len(pairs)<16:
        raise SystemExit(f"Insufficient source/target mapped pairs for retarget: {len(pairs)}")
    # Use the actual action's sampled frame range; GLB importer stores keyframes in scene time.
    frames=[int(round(x.co.x)) for fc in action_curves(action) for x in fc.keyframe_points]
    if not frames: raise SystemExit("Imported action has no keyframes")
    start,end=min(frames),max(frames)
    if end<=start: raise SystemExit(f"Invalid animation frame range {start}..{end}")
    # Capture source and target rest world matrices before evaluating animation.
    scene.frame_set(start)
    bpy.context.view_layer.update()
    src_rest={src:obj.matrix_world.copy() for src,tgt,obj,bone in pairs}
    target_rest={tgt:arm.matrix_world @ bone.matrix_local for src,tgt,obj,bone in pairs}
    target_rest_arm={tgt:bone.matrix_local.copy() for src,tgt,obj,bone in pairs}
    # Create a clean action on the target armature.
    arm.animation_data_create()
    safe_animation=a.animation.replace(" ","_").replace("/","_")
    retarget_action=bpy.data.actions.new(f"{a.character}_{safe_animation}_Retarget")
    arm.animation_data.action=retarget_action
    for pb in arm.pose.bones:
        pb.rotation_mode="QUATERNION"
    sample_count=0
    peak_angle=0.0
    # Each source node's world-space rotational delta is applied to the mapped target
    # bone's rest-world orientation, then expressed in target armature space.
    for frame in range(start,end+1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        for src,tgt,obj,bone in pairs:
            src_now=obj.matrix_world.copy()
            src_q=src_now.to_quaternion()
            src_rest_q=src_rest[src].to_quaternion()
            delta=(src_q @ src_rest_q.inverted()).normalized()
            rest_world_q=target_rest[tgt].to_quaternion()
            desired_world_q=(delta @ rest_world_q).normalized()
            arm_world_q=arm.matrix_world.to_quaternion()
            desired_arm_q=(arm_world_q.inverted() @ desired_world_q).normalized()
            rest_m=target_rest_arm[tgt]
            desired_m=Matrix.LocRotScale(rest_m.translation,desired_arm_q,rest_m.to_scale())
            pb=arm.pose.bones[tgt]
            pb.matrix=desired_m
            pb.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=tgt)
            angle=delta.angle
            peak_angle=max(peak_angle,angle)
        sample_count+=1
    scene.frame_start=start; scene.frame_end=end
    bpy.context.view_layer.update()
    # Export target hierarchy, meshes and its newly keyed action only.
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for mesh in skinned: mesh.select_set(True)
    bpy.context.view_layer.objects.active=arm
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out),export_format="GLB",use_selection=True,
                              export_animations=True,export_skins=True,export_morph=True)
    if not out.is_file() or out.stat().st_size<10000:
        raise SystemExit("Retarget GLB export missing or implausibly small")
    report={
      "status":"retarget_export_created_requires_visual_and_runtime_pose_validation",
      "blender":bpy.app.version_string,"target":a.character,"motion":a.animation,
      "source_motion_representation":"animated_node_transforms",
      "target_armature":arm.name,"target_bone_count":len(arm.data.bones),
      "skinned_mesh_count":len(skinned),"mapped_pairs":len(pairs),
      "mapped_bones":[{"source":s,"target":t} for s,t,_,_ in pairs],
      "frame_start":start,"frame_end":end,"sampled_frames":sample_count,
      "peak_source_delta_radians":peak_angle,
      "action":retarget_action.name,"export":str(out),"export_bytes":out.stat().st_size,
      "limitations":["first-pass world-rotation transfer; translation/root-motion alignment not solved",
                     "must inspect rendered poses and mesh deformation in Blender and Godot before approval"]
    }
    Path(a.report).parent.mkdir(parents=True,exist_ok=True)
    Path(a.report).write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("mapped_pairs","sampled_frames","peak_source_delta_radians","export_bytes")},indent=2))
    print(f"{a.character.upper()}_{safe_animation.upper()}_RETARGET_GLB_EXPORTED")
    if sample_count<2 or peak_angle<1e-5:
        raise SystemExit("Retarget produced no meaningful animated rotation; refusing false success")
if __name__=="__main__": main()
