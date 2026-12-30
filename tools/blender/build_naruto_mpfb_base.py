import bpy, sys, os, math, importlib
from mathutils import Vector
from pathlib import Path

def dyn(module_suffix, symbol):
    for name in list(sys.modules):
        if name.endswith(module_suffix):
            mod=importlib.import_module(name)
            return getattr(mod, symbol)
    raise RuntimeError("MPFB2 module not loaded: "+module_suffix)

out=Path(os.environ.get("NARUTO_OUT","build/naruto/mpfb_base"))
renders=out/"renders"
renders.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
# Load MPFB2 directly from its official source distribution (src/ is on sys.path).
import addon_utils
mpfb = addon_utils.enable("bl_ext.user_default.mpfb", default_set=True, persistent=True)
if mpfb is None:
    raise RuntimeError("Blender addon_utils could not enable the installed MPFB2 extension")
if "bl_ext.user_default.mpfb" not in bpy.context.preferences.addons:
    raise RuntimeError("MPFB2 enabled without an addon-preferences entry; refusing to build")
HumanService = dyn("mpfb.services.humanservice", "HumanService")
HumanObjectProperties = dyn("mpfb.entities.objectproperties", "HumanObjectProperties")
human=HumanService.create_human()
# Male macro target; retain natural human proportions as the true volumetric base.
try:
    HumanObjectProperties.set_value("gender",0.0,entity_reference=human)
except Exception as exc:
    print("MPFB_GENDER_TARGET_WARNING",repr(exc))
rig=HumanService.add_builtin_rig(human,"game_engine")
bpy.context.view_layer.update()
# Find the created character hierarchy and mesh objects.
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
if not meshes: raise RuntimeError("MPFB2 created no mesh objects")
armatures=[o for o in bpy.context.scene.objects if o.type=="ARMATURE"]
if not armatures: raise RuntimeError("MPFB2 default game_engine rig was not created")
# center and scale human to approximately 1.8 m using actual mesh bounds
pts=[o.matrix_world @ Vector(corner) for o in meshes for corner in o.bound_box]
lo=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts)))
hi=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
height=hi.z-lo.z
if height<=0: raise RuntimeError("Invalid MPFB2 mesh bounds")
scale=1.78/height
root=human
root.scale=(scale,)*3
root.location.z=-lo.z*scale
bpy.context.view_layer.update()
# Camera/render setup: orthographic turntable views around real 3D meshes.
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in scene.render.bl_rna.properties['engine'].enum_items else 'BLENDER_EEVEE'
scene.render.resolution_x=900; scene.render.resolution_y=900; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=False
world=bpy.data.worlds.new("MPFB_World") if not bpy.data.worlds else bpy.data.worlds[0]
scene.world=world; world.color=(0.12,0.12,0.12)
# material neutral clay
for o in meshes:
    for m in o.data.materials:
        if m: m.diffuse_color=(0.55,0.48,0.42,1)
center=Vector((0,0,0.9))
views={"FRONT":(0,-5,1.0),"SIDE":(5,0,1.0),"BACK":(0,5,1.0),"THREE_QUARTER":(3,-4,1.0)}
for label,pos in views.items():
    cam_data=bpy.data.cameras.new("Cam_"+label); cam=bpy.data.objects.new("Cam_"+label,cam_data); scene.collection.objects.link(cam)
    cam.location=pos; cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'; cam.data.ortho_scale=2.25; scene.camera=cam
    scene.render.filepath=str(renders/(label+".png"))
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam,do_unlink=True)
# Export all character meshes and skeleton only.
bpy.ops.object.select_all(action="DESELECT")
for o in meshes+armatures: o.select_set(True)
bpy.context.view_layer.objects.active=armatures[0]
glb=out/"MPFB2_Male_Base.glb"
bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",use_selection=True,export_yup=True,export_apply=True)
if not glb.exists() or glb.stat().st_size<10000: raise RuntimeError("MPFB2 GLB export missing or suspiciously small")
print("MPFB2_BASE_EXPORT_OK",glb,glb.stat().st_size,"meshes",len(meshes),"armatures",len(armatures))
