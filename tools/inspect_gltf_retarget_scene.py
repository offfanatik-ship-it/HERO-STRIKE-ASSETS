#!/usr/bin/env python3
"""Inspect Blender's imported GLB animation and target rig before retargeting."""
import argparse, json, sys
from pathlib import Path
import bpy

def describe(label, before):
    rows=[]
    for obj in sorted((o for o in bpy.data.objects if o.name not in before), key=lambda x:x.name):
        row={"name":obj.name,"type":obj.type,"parent":obj.parent.name if obj.parent else None,
             "animation_data":bool(obj.animation_data),
             "action":obj.animation_data.action.name if obj.animation_data and obj.animation_data.action else None}
        if obj.type=="ARMATURE":
            row["bones"]=[{"name":b.name,"parent":b.parent.name if b.parent else None,
                           "head":list(b.head_local),"tail":list(b.tail_local)} for b in obj.data.bones]
        if obj.type=="MESH":
            row["vertex_groups"]=[g.name for g in obj.vertex_groups]
            row["armature_modifiers"]=[m.object.name for m in obj.modifiers if m.type=="ARMATURE" and m.object]
        rows.append(row)
    return rows

def action_curves(action):
    """Support legacy Actions (Blender <=4.3) and layered Actions (Blender >=4.4)."""
    legacy = getattr(action, "fcurves", None)
    if legacy is not None:
        return list(legacy)
    curves=[]
    seen=set()
    for layer in getattr(action, "layers", []):
        for strip in getattr(layer, "strips", []):
            for slot in getattr(action, "slots", []):
                try:
                    bag=strip.channelbag(slot)
                except (TypeError, RuntimeError, AttributeError):
                    bag=None
                if bag is None:
                    continue
                for fc in getattr(bag, "fcurves", []):
                    key=(fc.data_path,fc.array_index,fc.group.name if fc.group else "")
                    if key not in seen:
                        seen.add(key); curves.append(fc)
    return curves

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--target",required=True)
    ap.add_argument("--motion",required=True)
    ap.add_argument("--output",required=True)
    argv=sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("Blender did not forward script arguments after '--': " + repr(sys.argv))
    a=ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    before=set(o.name for o in bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=a.target)
    target=describe("target",before)
    before=set(o.name for o in bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=a.motion)
    motion=describe("motion",before)
    actions=[]
    for action in bpy.data.actions:
        curves=[]
        for fc in action_curves(action):
            curves.append({"data_path":fc.data_path,"array_index":fc.array_index,
                           "keyframes":len(fc.keyframe_points)})
        actions.append({"name":action.name,"fcurves":len(curves),"curves":curves[:24],
                        "layers":len(getattr(action,"layers",[])),
                        "slots":len(getattr(action,"slots",[]))})
    report={"blender":bpy.app.version_string,"target_file":a.target,"motion_file":a.motion,
            "target_objects":target,"motion_objects":motion,"actions":actions,
            "summary":{"target_armatures":sum(x["type"]=="ARMATURE" for x in target),
                       "motion_armatures":sum(x["type"]=="ARMATURE" for x in motion),
                       "motion_animated_objects":sum(x["animation_data"] for x in motion),
                       "actions":len(actions)}}
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report["summary"],indent=2))
    print("GLTF_RETARGET_IMPORT_PROBE_COMPLETE")
    if report["summary"]["target_armatures"]<1: raise SystemExit("Target GLB did not import an armature")
    if report["summary"]["motion_animated_objects"]<1 and not actions: raise SystemExit("Motion GLB contains no imported animation data")
if __name__=="__main__": main()
