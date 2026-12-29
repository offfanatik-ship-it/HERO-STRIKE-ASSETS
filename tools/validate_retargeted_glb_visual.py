#!/usr/bin/env python3
"""Render and numerically validate a retargeted GLB in Blender."""
import argparse, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

def args_after_dash():
    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--character", default="ichigo")
    ap.add_argument("--input", required=True)
    ap.add_argument("--out-dir", required=True)
    return ap.parse_args(argv)

def evaluated_vertices(meshes, depsgraph):
    result = {}
    for obj in meshes:
        ev = obj.evaluated_get(depsgraph)
        mesh = ev.to_mesh()
        try:
            # Deterministic sampling bounds memory while retaining broad body coverage.
            step = max(1, int(len(mesh.vertices) // 2500))
            coords = []
            # Blender's bpy_prop_collection does not support Python slice steps;
            # index the collection explicitly for version-independent sampling.
            for index in range(0, len(mesh.vertices), step):
                v = mesh.vertices[index]
                p = ev.matrix_world @ v.co
                coords.extend((p.x, p.y, p.z))
            result[obj.name] = coords
        finally:
            ev.to_mesh_clear()
    return result

def displacement(a, b):
    total = 0.0
    count = 0
    peak = 0.0
    per_mesh = {}
    for name in set(a) & set(b):
        aa, bb = a[name], b[name]
        mesh_total = 0.0
        mesh_count = 0
        mesh_peak = 0.0
        for i in range(0, min(len(aa), len(bb)), 3):
            dx,dy,dz = bb[i]-aa[i], bb[i+1]-aa[i+1], bb[i+2]-aa[i+2]
            d2 = dx*dx+dy*dy+dz*dz
            total += d2
            count += 1
            mesh_total += d2
            mesh_count += 1
            distance = math.sqrt(d2)
            peak = max(peak, distance)
            mesh_peak = max(mesh_peak, distance)
        per_mesh[name] = {
            "rms": math.sqrt(mesh_total/max(1, mesh_count)),
            "peak": mesh_peak,
            "points": mesh_count,
        }
    return {
        "rms": math.sqrt(total/max(1,count)),
        "peak": peak,
        "points": count,
        "per_mesh": per_mesh,
    }

def main():
    a=args_after_dash()
    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=a.input)
    scene=bpy.context.scene
    armatures=[o for o in scene.objects if o.type=="ARMATURE"]
    meshes=[o for o in scene.objects if o.type=="MESH" and any(m.type=="ARMATURE" for m in o.modifiers)]
    if len(armatures)!=1 or not meshes:
        raise SystemExit(f"Expected one armature and skinned meshes; armatures={len(armatures)} skinned_meshes={len(meshes)}")
    arm=armatures[0]
    actions=[x for x in bpy.data.actions if f"{a.character}_Idle_relaxed_Retarget" in x.name]
    if not actions:
        actions=list(bpy.data.actions)
    if not actions:
        raise SystemExit("No animation action found in exported GLB")
    arm.animation_data_create()
    arm.animation_data.action=actions[0]
    frames=sorted({int(round(k.co.x)) for fc in actions[0].fcurves for k in fc.keyframe_points}) if hasattr(actions[0],"fcurves") else []
    if not frames:
        frames=list(range(scene.frame_start,scene.frame_end+1))
    start, middle, end=frames[0], frames[len(frames)//2], frames[-1]
    samples={}
    for frame in (start,middle,end):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        samples[frame]=evaluated_vertices(meshes,bpy.context.evaluated_depsgraph_get())
    metrics={
      "start_to_middle":displacement(samples[start],samples[middle]),
      "start_to_end":displacement(samples[start],samples[end]),
      "middle_to_end":displacement(samples[middle],samples[end])
    }
    # Build a neutral studio setup around the skinned character for inspectable PNGs.
    scene.frame_set(middle); bpy.context.view_layer.update()
    depsgraph=bpy.context.evaluated_depsgraph_get()
    points=[]
    for obj in meshes:
        ev=obj.evaluated_get(depsgraph); me=ev.to_mesh()
        point_step = max(1, int(len(me.vertices) // 1000))
        points.extend(
            ev.matrix_world @ me.vertices[index].co
            for index in range(0, len(me.vertices), point_step)
        )
        ev.to_mesh_clear()
    if not points: raise SystemExit("No evaluated mesh vertices available for render")
    lo=Vector((min(p.x for p in points),min(p.y for p in points),min(p.z for p in points)))
    hi=Vector((max(p.x for p in points),max(p.y for p in points),max(p.z for p in points)))
    center=(lo+hi)*0.5
    radius=max((hi-lo).length*0.5,0.5)
    bpy.ops.object.camera_add(location=center+Vector((radius*2.8,-radius*4.2,radius*1.5)))
    camera=bpy.context.object; camera.name="ValidationCamera"
    direction=center-camera.location
    camera.rotation_euler=direction.to_track_quat("-Z","Y").to_euler()
    camera.data.lens=55; scene.camera=camera
    for loc, power, size in [
      (center+Vector((radius*2,-radius*2,radius*3)),1800,radius*2),
      (center+Vector((-radius*3,-radius,radius*1.5)),1100,radius*2),
      (center+Vector((0,radius*3,radius*2)),1400,radius*1.5)
    ]:
        bpy.ops.object.light_add(type="AREA",location=loc)
        light=bpy.context.object; light.data.energy=power; light.data.shape="DISK"; light.data.size=size
        light.rotation_euler=(center-light.location).to_track_quat("-Z","Y").to_euler()
    engine_ids={item.identifier for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engine_ids else "BLENDER_EEVEE"
    scene.render.resolution_x=720; scene.render.resolution_y=720; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.film_transparent=False
    # Empty factory scenes may have no World datablock in Blender 5.x.
    # Create one before assigning the neutral background color.
    if scene.world is None:
        scene.world = bpy.data.worlds.new("RetargetValidationWorld")
    scene.world.color=(0.055,0.055,0.055)
    scene.view_settings.view_transform="Standard"
    renders=[]
    for frame in (start,middle,end):
        scene.frame_set(frame); bpy.context.view_layer.update()
        path=out/f"{a.character}-pose-{frame:04d}.png"
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        if not path.is_file() or path.stat().st_size<1000:
            raise SystemExit(f"Pose render missing or empty: {path}")
        renders.append(str(path))
    peak_rms=max(v["rms"] for v in metrics.values())
    peak_vertex=max(v["peak"] for v in metrics.values())
    # Retargeting must not explode or scatter a character. A non-zero displacement
    # alone is insufficient: the previous audit accepted detached mesh fragments.
    if peak_rms > 0.15 or peak_vertex > 1.0:
        mesh_peaks = {}
        for metric in metrics.values():
            for mesh_name, mesh_metric in metric.get("per_mesh", {}).items():
                mesh_peaks[mesh_name] = max(mesh_peaks.get(mesh_name, 0.0), mesh_metric["peak"])
        worst_mesh = max(mesh_peaks, key=mesh_peaks.get) if mesh_peaks else "unknown"
        raise SystemExit(
            f"{a.character}: deformation is outside safe visual bounds "
            f"(peak_rms={peak_rms:.6f}, peak_vertex={peak_vertex:.6f}, "
            f"worst_mesh={worst_mesh}, mesh_peak={mesh_peaks.get(worst_mesh, 0.0):.6f}); "
            "rejecting retarget instead of reporting a false pass"
        )
    report={
      "status":"visual_pose_renders_created",
      "blender":bpy.app.version_string,
      "armature":arm.name,
      "skinned_meshes":[m.name for m in meshes],
      "animation":actions[0].name,
      "frames":{"start":start,"middle":middle,"end":end},
      "vertex_displacement":metrics,
      "renders":renders
    }
    (out/f"{a.character}-visual-validation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    if max(v["rms"] for v in metrics.values()) < 1e-5:
        raise SystemExit(f"{a.character}: retargeted animation does not measurably deform the skinned mesh")

if __name__=="__main__":
    main()
