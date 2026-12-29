#!/usr/bin/env python3
"""Rebuild Naruto from the supplied source mesh with a humanoid skin, clips and review renders.

This script deliberately never creates replacement body geometry from primitives. It keeps
the authored source meshes/materials and fails rather than publishing an unskinned fallback.
"""
from pathlib import Path
import json, math
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "build/character-source/Naruto/naruto.fbx"
OUT = ROOT / "GodotProject/Assets/Characters/Imported/naruto.glb"
REPORT = ROOT / "GodotProject/Assets/Characters/Imported/naruto-rebuild-report.json"
RENDERS = ROOT / "artifacts/naruto-control"
FPS = 24

if not SOURCE.is_file():
    raise SystemExit(f"Naruto source FBX missing: {SOURCE}")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("Naruto FBX contains no authored mesh geometry")

# Preserve the source model and compute its actual bounds; no proxy primitives are added.
points = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
hi = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
size = hi - lo
if size.z <= 0.1 or size.x <= 0.05:
    raise SystemExit(f"Invalid source dimensions: {tuple(size)}")
cx, cy = (lo.x + hi.x) * .5, (lo.y + hi.y) * .5
z = lambda f: lo.z + size.z * f
x = lambda f: cx + size.x * f
yfront = cy - size.y * .28
yback = cy + size.y * .28

arm = bpy.data.armatures.new("Naruto_Humanoid")
rig = bpy.data.objects.new("Naruto_Humanoid", arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")

specs = {}
def bone(name, a, b, parent=None, deform=True):
    specs[name] = (a, b, parent, deform)

# Human proportions mapped to source bounds (roughly 6.7 heads tall).
bone("Root", (cx,cy,z(.02)), (cx,cy,z(.50)), None, False)
bone("Hips", (cx,cy,z(.48)), (cx,cy,z(.56)), "Root")
bone("Spine", (cx,cy,z(.56)), (cx,cy,z(.66)), "Hips")
bone("Chest", (cx,cy,z(.66)), (cx,cy,z(.76)), "Spine")
bone("UpperChest", (cx,cy,z(.76)), (cx,cy,z(.80)), "Chest")
bone("Neck", (cx,cy,z(.80)), (cx,cy,z(.86)), "UpperChest")
bone("Head", (cx,cy,z(.86)), (cx,cy,z(.99)), "Neck")
for side, s in (("Left",1),("Right",-1)):
    sx = cx + s*size.x*.16
    ex = cx + s*size.x*.31
    wx = cx + s*size.x*.43
    hx = cx + s*size.x*.47
    bone(side+"Shoulder",(cx+s*size.x*.12,cy,z(.77)),(sx,cy,z(.76)),"UpperChest")
    bone(side+"UpperArm",(sx,cy,z(.76)),(ex,cy,z(.67)),side+"Shoulder")
    bone(side+"LowerArm",(ex,cy,z(.67)),(wx,cy,z(.59)),side+"UpperArm")
    bone(side+"Hand",(wx,cy,z(.59)),(hx,cy,z(.58)),side+"LowerArm")
    # Five finger chains, small but valid deform bones.
    for finger, off in (("Thumb",-.025),("Index",-.012),("Middle",0),("Ring",.012),("Little",.024)):
        start=(hx,cy+off,z(.58))
        mid=(hx+s*size.x*.035,cy+off,z(.575))
        end=(hx+s*size.x*.055,cy+off,z(.57))
        bone(side+finger+"Proximal",start,mid,side+"Hand")
        bone(side+finger+"Distal",mid,end,side+finger+"Proximal")
    hipx=cx+s*size.x*.09
    knee=hipx+s*size.x*.015
    ankle=hipx
    bone(side+"UpperLeg",(hipx,cy,z(.51)),(knee,cy,z(.28)),"Hips")
    bone(side+"LowerLeg",(knee,cy,z(.28)),(ankle,cy,z(.075)),side+"UpperLeg")
    bone(side+"Foot",(ankle,cy,z(.075)),(ankle,cy-size.y*.10,z(.035)),side+"LowerLeg")
    bone(side+"Toes",(ankle,cy-size.y*.10,z(.035)),(ankle,cy-size.y*.15,z(.03)),side+"Foot")

edit={}
for name,(a,b,parent,deform) in specs.items():
    eb=arm.edit_bones.new(name); eb.head=a; eb.tail=b; eb.use_deform=deform; edit[name]=eb
for name,(_,_,parent,_) in specs.items():
    if parent: edit[name].parent=edit[parent]
bpy.ops.object.mode_set(mode="OBJECT")

# Bind the authored meshes with Blender's heat-map weights. Fail closed if any mesh cannot bind.
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
for obj in meshes: obj.select_set(True)
bpy.context.view_layer.objects.active=rig
try:
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
except Exception as exc:
    raise SystemExit(f"Automatic humanoid skinning failed; refusing debug rig: {exc}")
for obj in meshes:
    if obj.parent != rig or not obj.vertex_groups:
        raise SystemExit(f"Mesh did not receive skin weights: {obj.name}")

# Keep authored color families; normalize materials to a clean anime-friendly Principled setup.
for mat in bpy.data.materials:
    if not mat.use_nodes: mat.use_nodes=True
    bs=next((n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED"),None)
    if bs:
        bs.inputs["Roughness"].default_value=.82
        if "Metallic" in bs.inputs: bs.inputs["Metallic"].default_value=0.0

# Keyframed animation set. Each clip has a distinct named action and real bone tracks.
def set_rot(pb, axis, value):
    pb.rotation_mode="XYZ"
    e=list(pb.rotation_euler); e[axis]=value; pb.rotation_euler=e

def make_action(name, frames, pose_fn, loop=False):
    act=bpy.data.actions.new(name)
    rig.animation_data_create(); rig.animation_data.action=act
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        for pb in rig.pose.bones:
            pb.rotation_mode="XYZ"; pb.rotation_euler=(0,0,0)
        pose_fn(frame)
        for pb in rig.pose.bones:
            if pb.name in {"Root","Hips","Spine","Chest","UpperChest","Neck","Head"} or any(k in pb.name for k in ("UpperArm","LowerArm","UpperLeg","LowerLeg","Hand","Foot")):
                pb.keyframe_insert(data_path="rotation_euler",frame=frame,group=pb.name)
    act["loop"]=loop
    return act

def cyc(frame, phase, amp): return math.sin((frame-1)/12*math.tau+phase)*amp
def idle(f):
    set_rot(rig.pose.bones["Chest"],1,cyc(f,0,.025))
    set_rot(rig.pose.bones["Head"],1,cyc(f,.4,.012))
def walk(f):
    a=cyc(f,0,.32)
    set_rot(rig.pose.bones["LeftUpperLeg"],1,a); set_rot(rig.pose.bones["RightUpperLeg"],1,-a)
    set_rot(rig.pose.bones["LeftUpperArm"],1,-a*.7); set_rot(rig.pose.bones["RightUpperArm"],1,a*.7)
    set_rot(rig.pose.bones["LeftLowerLeg"],1,max(0,-a)*.7); set_rot(rig.pose.bones["RightLowerLeg"],1,max(0,a)*.7)
def run(f):
    a=cyc(f,0,.68)
    set_rot(rig.pose.bones["LeftUpperLeg"],1,a); set_rot(rig.pose.bones["RightUpperLeg"],1,-a)
    set_rot(rig.pose.bones["LeftUpperArm"],1,-a); set_rot(rig.pose.bones["RightUpperArm"],1,a)
    set_rot(rig.pose.bones["LeftLowerArm"],1,.35); set_rot(rig.pose.bones["RightLowerArm"],1,.35)
    set_rot(rig.pose.bones["LeftLowerLeg"],1,max(0,-a)*1.0); set_rot(rig.pose.bones["RightLowerLeg"],1,max(0,a)*1.0)
def jump(f):
    set_rot(rig.pose.bones["LeftUpperLeg"],1,.35); set_rot(rig.pose.bones["RightUpperLeg"],1,-.35)
    set_rot(rig.pose.bones["LeftUpperArm"],1,-.8); set_rot(rig.pose.bones["RightUpperArm"],1,.8)
def landing(f):
    set_rot(rig.pose.bones["Spine"],1,-.18); set_rot(rig.pose.bones["LeftUpperLeg"],1,.65); set_rot(rig.pose.bones["RightUpperLeg"],1,.65)
def attack(f):
    t=(f-1)/12
    set_rot(rig.pose.bones["Chest"],1,-.22 if t<.5 else .32 if t<1 else 0)
    set_rot(rig.pose.bones["RightUpperArm"],1,-1.15 if t<1 else .15)
    set_rot(rig.pose.bones["RightLowerArm"],1,-.5 if t<1 else 0)
def combo(f):
    set_rot(rig.pose.bones["Chest"],1,cyc(f,0,.28))
    set_rot(rig.pose.bones["RightUpperArm"],1,cyc(f,1,.95))
    set_rot(rig.pose.bones["LeftUpperArm"],1,cyc(f,3,.75))
def special(f):
    set_rot(rig.pose.bones["LeftUpperArm"],1,-1.0); set_rot(rig.pose.bones["RightUpperArm"],1,1.0)
    set_rot(rig.pose.bones["Chest"],1,cyc(f,0,.12))
def block(f):
    set_rot(rig.pose.bones["LeftUpperArm"],1,-1.0); set_rot(rig.pose.bones["RightUpperArm"],1,1.0)
    set_rot(rig.pose.bones["LeftLowerArm"],1,-.7); set_rot(rig.pose.bones["RightLowerArm"],1,-.7)
def dodge(f):
    set_rot(rig.pose.bones["Spine"],1,-.35); set_rot(rig.pose.bones["Chest"],1,.25)
    set_rot(rig.pose.bones["LeftUpperLeg"],1,.45); set_rot(rig.pose.bones["RightUpperLeg"],1,-.35)
def hit(f):
    set_rot(rig.pose.bones["Spine"],1,-.28); set_rot(rig.pose.bones["Head"],1,.22)
    set_rot(rig.pose.bones["LeftUpperArm"],1,.55); set_rot(rig.pose.bones["RightUpperArm"],1,-.55)
def death(f):
    set_rot(rig.pose.bones["Spine"],1,-.9); set_rot(rig.pose.bones["Head"],1,.35)
    set_rot(rig.pose.bones["LeftUpperLeg"],1,.6); set_rot(rig.pose.bones["RightUpperLeg"],1,-.5)

clips=[("HS_Idle",idle,25,True),("HS_Walk",walk,25,True),("HS_Run",run,25,True),
("HS_Jump",jump,18,False),("HS_Landing",landing,12,False),("HS_Attack",attack,25,False),
("HS_Combo",combo,37,False),("HS_Special",special,37,False),("HS_Block",block,18,True),
("HS_Dodge",dodge,18,False),("HS_Hit",hit,12,False),("HS_Death",death,37,False)]
for name,fn,end,loop in clips:
    make_action(name,[1,max(2,end//3),max(3,(end*2)//3),end],fn,loop)
bpy.context.scene.render.fps=FPS
bpy.context.scene.frame_end=37

# Render review angles from the actual source-derived mesh (not an illustration).
RENDERS.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
scene.render.engine="BLENDER_EEVEE_NEXT"
scene.render.resolution_x=900
scene.render.resolution_y=1200
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.film_transparent=False
scene.world.color=(0.12,0.12,0.12)
target=Vector((cx,cy,z(.52)))
def aim(obj, point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()
def camera(name, loc, target_point, scale):
    data=bpy.data.cameras.new(name); data.type="ORTHO"; data.ortho_scale=scale
    obj=bpy.data.objects.new(name,data); scene.collection.objects.link(obj)
    obj.location=loc; aim(obj,target_point); return obj
def area_light(name,loc,power,size):
    data=bpy.data.lights.new(name,"AREA"); data.energy=power; data.shape="DISK"; data.size=size
    obj=bpy.data.objects.new(name,data); scene.collection.objects.link(obj); obj.location=loc; aim(obj,target)
for name,loc,power,size_l in [
    ("Key", (cx-size.x*1.6,cy-size.z*1.8,z(.95)+size.z),1800,5),
    ("Fill",(cx+size.x*1.8,cy-size.z,z(.65)+size.z*.6),900,4),
    ("Rim",(cx,cy+size.z*1.8,z(.85)+size.z),1500,3)]:
    area_light(name,loc,power,size_l)
views=[
 ("FRONT",(cx,cy-size.z*3,z(.52)),target,size.z*1.35,1),
 ("SIDE",(cx+size.z*3,cy,z(.52)),target,size.z*1.35,1),
 ("BACK",(cx,cy+size.z*3,z(.52)),target,size.z*1.35,1),
 ("THREE_QUARTER",(cx-size.z*2,cy-size.z*2,z(.52)),target,size.z*1.35,1),
 ("FACE",(cx,cy-size.z*2,z(.91)),Vector((cx,cy,z(.90))),size.z*.48,1),
]
for name,loc,tgt,scale,frame in views:
    scene.frame_set(frame)
    cam=camera("Review_"+name,loc,tgt,scale); scene.camera=cam
    scene.render.filepath=str(RENDERS/(name.lower()+".png"))
    bpy.ops.render.render(write_still=True)
# Dedicated action-pose frame.
rig.animation_data.action=bpy.data.actions.get("HS_Attack")
scene.frame_set(13)
cam=camera("Review_ACTION",(cx-size.z*2,cy-size.z*2,z(.55)),target,size.z*1.4)
scene.camera=cam; scene.render.filepath=str(RENDERS/"action.png")
bpy.ops.render.render(write_still=True)

# Export the source-derived, skinned model and all named actions.
OUT.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
for obj in meshes+[rig]: obj.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.export_scene.gltf(filepath=str(OUT),export_format="GLB",export_animations=True,
    export_skins=True,export_materials="EXPORT",export_image_format="AUTO",
    export_apply=False,export_animation_mode='ACTIONS',export_nla_strips=False,export_yup=True)
if not OUT.is_file() or OUT.stat().st_size<10000:
    raise SystemExit("Naruto GLB export failed or is implausibly small")

report={
 "source":str(SOURCE),"output":str(OUT),"bytes":OUT.stat().st_size,
 "source_meshes":len(meshes),"armatures":1,"bones":len(specs),
 "actions":[x[0] for x in clips],"triangles":sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes),
 "source_dimensions":[round(v,4) for v in size],
 "weighting":"automatic heat-map skinning; all meshes required to bind",
 "primitive_proxy_geometry_created":False,
 "visual_similarity":"requires rendered review against supplied reference; not asserted automatically"
}
REPORT.write_text(json.dumps(report,indent=2),encoding="utf-8")
print("NARUTO_REBUILD_REPORT",json.dumps(report))
