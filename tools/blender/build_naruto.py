# Blender 4.x headless builder: Naruto Uzumaki turnaround-derived stylized game character.
# Run: blender --background --python tools/build_naruto_from_turnaround.py -- --out build/Naruto.glb --renders build/renders
import bpy, math, os, sys, argparse
from mathutils import Vector
from math import sin, cos, pi
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
ap=argparse.ArgumentParser(); ap.add_argument('--out',default='build/Naruto.glb'); ap.add_argument('--renders',default='build/renders'); args=ap.parse_args(argv)
os.makedirs(os.path.dirname(args.out) or '.',exist_ok=True); os.makedirs(args.renders,exist_ok=True)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
M={}
def material(n,c,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=.78; M[n]=m
for n,c,metal in [('Jacket Black',(.025,.035,.055),0),('Naruto Orange',(1,.19,.025),0),('Hair Gold',(1,.72,.015),0),('Skin',(1,.61,.39),0),('Eye Blue',(.025,.35,.95),0),('White',(.88,.9,.92),0),('Uzumaki Red',(.7,.018,.025),0),('Steel',(.43,.5,.57),.8),('Sandal',(.035,.025,.02),0),('Dark Ink',(.006,.009,.016),0)]: material(n,c,metal)
def loft(name,centers,radii,mat,sides=16):
 v=[]; f=[]
 for (x,y,z),(rx,ry) in zip(centers,radii):
  for j in range(sides):
   a=2*pi*j/sides; v.append((x+rx*cos(a),y+ry*sin(a),z))
 for i in range(len(centers)-1):
  for j in range(sides):
   a=i*sides+j; b=i*sides+(j+1)%sides; f.append((a,b,b+sides,a+sides))
 f += [tuple(range(sides-1,-1,-1)),tuple((len(centers)-1)*sides+j for j in range(sides))]
 me=bpy.data.meshes.new(name+'Mesh'); me.from_pydata(v,[],f); me.materials.append(M[mat]); me.update(); ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob)
 for p in me.polygons:p.use_smooth=True
 return ob
def patch(name,v,f,mat):
 me=bpy.data.meshes.new(name+'Mesh'); me.from_pydata(v,[],f); me.materials.append(M[mat]); me.update(); ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob); s=ob.modifiers.new('Tailored thickness','SOLIDIFY'); s.thickness=.012; b=ob.modifiers.new('Soft edges','BEVEL'); b.width=.008; b.segments=2; return ob
# Humanoid armature, 1.78 m; forward is -Y.
a=bpy.data.armatures.new('Naruto_Humanoid'); rig=bpy.data.objects.new('Naruto_Rig',a); bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig; rig.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
def B(n,h,t,p=None):
 b=a.edit_bones.new(n); b.head=h; b.tail=t
 if p:b.parent=a.edit_bones[p]
B('root',(0,0,.02),(0,0,.12)); B('pelvis',(0,0,.88),(0,0,1.02),'root'); B('spine',(0,0,1.02),(0,0,1.28),'pelvis'); B('chest',(0,0,1.28),(0,0,1.48),'spine'); B('neck',(0,0,1.48),(0,0,1.57),'chest'); B('head',(0,0,1.57),(0,0,1.78),'neck')
for side,s in [('L',-1),('R',1)]:
 B('upper_arm.'+side,(s*.19,0,1.43),(s*.39,0,1.19),'chest'); B('forearm.'+side,(s*.39,0,1.19),(s*.48,-.01,.98),'upper_arm.'+side); B('hand.'+side,(s*.48,-.01,.98),(s*.49,-.02,.89),'forearm.'+side)
 B('thigh.'+side,(s*.105,0,.91),(s*.12,0,.52),'pelvis'); B('shin.'+side,(s*.12,0,.52),(s*.12,-.015,.12),'thigh.'+side); B('foot.'+side,(s*.12,-.015,.12),(s*.12,-.17,.07),'shin.'+side)
bpy.ops.object.mode_set(mode='OBJECT'); rig.show_in_front=True
def bind(o,bones):
 for n in bones:o.vertex_groups.new(name=n)
 for v in o.data.vertices:
  co=v.co; ds=[]
  for n in bones:
   b=a.bones[n]; mid=(b.head_local+b.tail_local)*.5; ds.append((co-mid).length)
  ids=sorted(range(len(ds)),key=lambda i:ds[i])[:min(2,len(ds))]; ws=[1/(ds[i]+.12)**2 for i in ids]; total=sum(ws)
  for i,w in zip(ids,ws):o.vertex_groups[bones[i]].add([v.index],w/total,'REPLACE')
 mod=o.modifiers.new('Skin deformation','ARMATURE'); mod.object=rig; o.parent=rig
# Tailored torso and colored jacket panels.
o=loft('Jacket tailored shell',[(0,0,.91),(0,0,1.04),(0,0,1.22),(0,0,1.40),(0,0,1.49)],[(.18,.105),(.205,.12),(.235,.13),(.255,.125),(.16,.10)],'Jacket Black',20); bind(o,['pelvis','spine','chest'])
for s in [-1,1]:
 v=[]
 for z,w in [(1.02,.075),(1.13,.09),(1.31,.10),(1.43,.075)]:
  v += [(s*.025,-.125,z),(s*(.025+w),-.125,z)]
 o=patch('Orange tailored front '+str(s),v,[(0,1,3,2),(2,3,5,4),(4,5,7,6)],'Naruto Orange'); bind(o,['spine','chest'])
 o=loft('Orange side insert '+str(s),[(s*.17,0,1),(s*.19,0,1.12),(s*.20,0,1.29)],[(.035,.09),(.035,.095),(.03,.085)],'Naruto Orange',12); bind(o,['pelvis','spine'])
o=loft('High black collar',[(0,0,1.43),(0,0,1.52),(0,0,1.58)],[(.155,.10),(.145,.095),(.125,.085)],'Dark Ink',20); bind(o,['chest','neck'])
o=loft('Central zipper',[(0,-.139,1),(0,-.151,1.43)],[(.008,.006),(.008,.006)],'Steel',8); bind(o,['spine','chest'])
# Pants, sandals, legs and arms are smooth lofted garment/limb meshes.
for side,s in [('L',-1),('R',1)]:
 o=loft('Orange trouser '+side,[(s*.105,0,.96),(s*.12,0,.78),(s*.12,0,.55),(s*.12,-.005,.28),(s*.12,-.01,.15)],[(.105,.09),(.10,.085),(.078,.07),(.07,.065),(.075,.07)],'Naruto Orange'); bind(o,['thigh.'+side,'shin.'+side])
 o=loft('Sandal sole '+side,[(s*.12,-.06,.045),(s*.12,-.12,.045),(s*.12,-.20,.045)],[(.075,.045),(.078,.045),(.065,.04)],'Sandal',12); bind(o,['foot.'+side])
 o=loft('Foot '+side,[(s*.12,-.08,.07),(s*.12,-.16,.075)],[(.05,.04),(.055,.04)],'Skin',12); bind(o,['foot.'+side])
 for k in range(2):
  o=loft('Sandal strap '+side+str(k),[(s*.12-.045,-.11-k*.035,.105),(s*.12+.045,-.11-k*.035,.105)],[(.012,.012),(.012,.012)],'Dark Ink',8); bind(o,['foot.'+side])
 o=loft('Sleeve upper '+side,[(s*.19,0,1.43),(s*.27,0,1.34),(s*.36,0,1.20)],[(.105,.10),(.095,.09),(.075,.075)],'Jacket Black'); bind(o,['upper_arm.'+side])
 o=loft('Sleeve forearm '+side,[(s*.36,0,1.20),(s*.42,-.005,1.08),(s*.48,-.01,.98)],[(.075,.075),(.067,.065),(.055,.055)],'Jacket Black'); bind(o,['forearm.'+side])
 o=loft('Hand '+side,[(s*.49,-.02,.96),(s*.50,-.03,.90)],[(.045,.035),(.035,.03)],'Skin',12); bind(o,['hand.'+side])
# Head with shaped jaw/cheek profile and explicit anime facial features.
o=loft('Anime head',[(0,0,1.56),(0,-.005,1.60),(0,0,1.68),(0,.005,1.75),(0,.005,1.80)],[(.105,.09),(.135,.115),(.145,.12),(.13,.11),(.10,.085)],'Skin',24); bind(o,['head'])
for s in [-1,1]:
 for label,z,rad,material_name,y in [('Eye white',1.685,.043,'White',-.105),('Blue iris',1.685,.021,'Eye Blue',-.127),('Pupil',1.685,.009,'Dark Ink',-.139)]:
  o=loft(label+' '+str(s),[(s*.057,y,z),(s*.057,y-.005,z)],[(rad,.009),(rad,.009)],material_name,12); bind(o,['head'])
 o=loft('Brow '+str(s),[(s*.02,-.119,1.727),(s*.095,-.103,1.73)],[(.009,.008),(.007,.007)],'Dark Ink',8); bind(o,['head'])
 for k in range(3):
  z=1.645-k*.022; o=loft('Whisker '+str(s)+' '+str(k),[(s*.075,-.112,z),(s*.115,-.09,z+.006)],[(.004,.004),(.003,.003)],'Dark Ink',6); bind(o,['head'])
o=loft('Nose',[(0,-.112,1.66),(0,-.139,1.645)],[(.012,.01),(.009,.008)],'Skin',8); bind(o,['head'])
o=loft('Mouth',[( -.025,-.112,1.61),(.025,-.112,1.61)],[(.003,.003),(.003,.003)],'Dark Ink',6); bind(o,['head'])
# Hair cap and individually swept, curved, tapered polygon locks (not cones).
o=loft('Hair cap',[(0,.015,1.755),(0,.015,1.80),(0,.015,1.835)],[(.13,.105),(.145,.11),(.10,.08)],'Hair Gold',24); bind(o,['head'])
def spike(n,pts,w=.05):
 v=[]; f=[]
 for i,p in enumerate(pts):
  t=i/(len(pts)-1); q=w*(1-t)**1.15+.001; v += [(p[0]-q,p[1],p[2]),(p[0],p[1]-.018,p[2]+q*.35),(p[0]+q,p[1],p[2])]
 for i in range(len(pts)-1):
  x=i*3; y=(i+1)*3; f += [(x,x+1,y+1,y),(x+1,x+2,y+2,y+1)]
 f.append((len(v)-3,len(v)-2,len(v)-1)); o=patch(n,v,f,'Hair Gold'); bind(o,['head'])
for i in range(15):
 t=2*pi*i/15; x=.105*cos(t); y=.015+.085*sin(t); spike('Swept hair lock %02d'%i,[(x,y,1.81),(x*1.25,y-.015,1.86),(x*1.55,y-.025,1.91+(i%3)*.018)],.047)
for i in range(5):
 x=(i-2)*.045; spike('Forelock %02d'%i,[(x,-.085,1.82),(x*1.12,-.13,1.86),(x*1.35,-.145,1.91+(i%2)*.02)],.038)
# Headband cloth, metal plate, engraved spiral, trailing cloth tabs.
o=loft('Headband cloth',[(0,-.09,1.755),(0,-.12,1.775),(0,-.10,1.795)],[(.15,.025)]*3,'Dark Ink',20); bind(o,['head'])
o=loft('Forehead metal plate',[(0,-.145,1.765),(0,-.15,1.785)],[(.085,.012)]*2,'Steel',16); bind(o,['head'])
def ribbon(name,coords,material_name,width=.004,bone_name='head'):
 v=[]
 for x,y,z in coords:v += [(x-width,y,z),(x+width,y,z)]
 f=[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(coords)-1)]; o=patch(name,v,f,material_name); bind(o,[bone_name])
coords=[]
for i in range(32):
 t=i/31*2*pi*1.5; r=.004+.027*i/31; coords.append((r*cos(t),-.166,1.775+r*sin(t)))
ribbon('Konoha spiral engraving',coords,'Dark Ink',.002)
for s in [-1,1]:
 ribbon('Headband tail '+str(s),[(s*.12,.02,1.78),(s*.24,.08,1.77),(s*.37,.12,1.73),(s*.45,.15,1.70)],'Dark Ink',.018)
# Right thigh bandage, utility belt/pouch and red Uzumaki back emblem.
o=loft('White thigh bandage',[(.12,-.002,.57),(.12,-.002,.64),(.12,-.002,.70)],[(.085,.078),(.09,.08),(.092,.082)],'White'); bind(o,['thigh.R'])
o=loft('Utility belt',[(0,0,.94),(0,0,.98)],[(.205,.115)]*2,'Dark Ink',20); bind(o,['pelvis'])
o=loft('Ninja pouch',[(.19,-.01,.88),(.19,-.02,.99)],[(.055,.055),(.06,.06)],'Sandal',12); bind(o,['pelvis'])
coords=[]
for i in range(48):
 t=i/47*2*pi*1.6; r=.012+.065*i/47; coords.append((r*cos(t),.133,1.25+r*sin(t)))
ribbon('Uzumaki back spiral emblem',coords,'Uzumaki Red',.006,'chest')
# Named animation actions with keyframed humanoid poses.
rig.animation_data_create()
clips={
'Idle':[(1,{}),(18,{'spine':(.015,0,.01),'head':(0,0,-.02)}),(36,{})],
'Walk':[(1,{'upper_arm.L':(.25,0,0),'upper_arm.R':(-.25,0,0),'thigh.L':(-.38,0,0),'thigh.R':(.38,0,0)}),(9,{'upper_arm.L':(-.25,0,0),'upper_arm.R':(.25,0,0),'thigh.L':(.38,0,0),'thigh.R':(-.38,0,0)}),(17,{'upper_arm.L':(.25,0,0),'upper_arm.R':(-.25,0,0),'thigh.L':(-.38,0,0),'thigh.R':(.38,0,0)})],
'Run':[(1,{'upper_arm.L':(.85,0,0),'upper_arm.R':(-.85,0,0),'thigh.L':(-.8,0,0),'thigh.R':(.8,0,0)}),(6,{'upper_arm.L':(-.85,0,0),'upper_arm.R':(.85,0,0),'thigh.L':(.8,0,0),'thigh.R':(-.8,0,0)}),(12,{'upper_arm.L':(.85,0,0),'upper_arm.R':(-.85,0,0),'thigh.L':(-.8,0,0),'thigh.R':(.8,0,0)})],
'Jump':[(1,{}),(5,{'thigh.L':(-.45,0,0),'thigh.R':(-.45,0,0),'upper_arm.L':(.8,0,0),'upper_arm.R':(-.8,0,0)}),(14,{'thigh.L':(-.45,0,0),'thigh.R':(-.45,0,0),'upper_arm.L':(.8,0,0),'upper_arm.R':(-.8,0,0)})],
'Landing':[(1,{'thigh.L':(.5,0,0),'thigh.R':(.5,0,0),'spine':(.25,0,0)}),(8,{})],
'Attack':[(1,{}),(4,{'chest':(0,0,-.25),'upper_arm.R':(-1.2,0,0),'forearm.R':(-.7,0,0)}),(8,{'chest':(0,0,.2),'upper_arm.R':(.6,0,0)}),(12,{})],
'Combo':[(1,{}),(4,{'upper_arm.R':(-1,0,0),'forearm.R':(-.8,0,0)}),(7,{'upper_arm.L':(-1,0,0),'forearm.L':(-.8,0,0)}),(10,{'upper_arm.R':(-1.3,0,0)}),(15,{})],
'Special':[(1,{}),(6,{'upper_arm.L':(-1.1,0,0),'upper_arm.R':(1.1,0,0),'spine':(-.15,0,0)}),(12,{'upper_arm.L':(-.6,0,0),'upper_arm.R':(.6,0,0)}),(18,{})],
'Block':[(1,{'upper_arm.L':(-1.1,0,0),'upper_arm.R':(-1.1,0,0),'forearm.L':(-.6,0,0),'forearm.R':(.6,0,0)}),(12,{'upper_arm.L':(-1.1,0,0),'upper_arm.R':(-1.1,0,0),'forearm.L':(-.6,0,0),'forearm.R':(.6,0,0)})],
'Dodge':[(1,{}),(4,{'spine':(0,0,.65),'thigh.L':(-.35,0,0),'thigh.R':(.35,0,0)}),(8,{'spine':(0,0,-.45)}),(12,{})],
'Hit':[(1,{}),(3,{'spine':(.3,0,.3),'head':(.2,0,.2),'upper_arm.L':(.5,0,0)}),(8,{})],
'Death':[(1,{}),(8,{'spine':(.8,0,0),'head':(.3,0,0),'thigh.L':(.6,0,0),'thigh.R':(.6,0,0)}),(20,{'spine':(1.2,0,0),'thigh.L':(1.1,0,0),'thigh.R':(1.1,0,0)})]}
for name,keys in clips.items():
 rig.animation_data.action=None
 for fr,rots in keys:
  for pb in rig.pose.bones:
   pb.rotation_mode='XYZ'; pb.rotation_euler=rots.get(pb.name,(0,0,0)); pb.keyframe_insert(data_path='rotation_euler',frame=fr,group=pb.name)
 act=rig.animation_data.action; act.name=name; act.use_fake_user=True
rig.animation_data.action=None
for name in clips:
 tr=rig.animation_data.nla_tracks.new(); tr.name=name; tr.strips.new(name,1,bpy.data.actions[name])
# Camera/render proof sheets.
scene=bpy.context.scene; scene.render.engine=('BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in scene.render.bl_rna.properties['engine'].enum_items else 'BLENDER_EEVEE'); scene.render.resolution_x=960; scene.render.resolution_y=960; scene.render.resolution_percentage=100
world=bpy.data.worlds.new('Naruto Studio') if not bpy.data.worlds else bpy.data.worlds[0]; scene.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.045,.05,.07,1)
for n,loc,power,size in [('Key',(-3,-4,5),900,4),('Fill',(3,-2,3),500,3),('Rim',(0,3,4),1100,3)]:
 d=bpy.data.lights.new(n,'AREA'); o=bpy.data.objects.new(n,d); bpy.context.collection.objects.link(o); o.location=loc; d.energy=power; d.shape='DISK'; d.size=size; o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
rig.hide_render=False
def cam(label,loc,target,scale):
 d=bpy.data.cameras.new(label); c=bpy.data.objects.new(label,d); bpy.context.collection.objects.link(c); c.location=loc; c.rotation_euler=(Vector(target)-c.location).to_track_quat('-Z','Y').to_euler(); d.type='ORTHO'; d.ortho_scale=scale; scene.camera=c; scene.render.filepath=os.path.join(args.renders,label+'.png'); bpy.ops.render.render(write_still=True)
for label,loc,target,scale in [('FRONT',(0,-5,1),(0,0,1),2.15),('SIDE',(5,0,1),(0,0,1),2.15),('BACK',(0,5,1),(0,0,1),2.15),('THREE_QUARTER',(3,-5,1),(0,0,1),2.15),('FACE',(0,-3,1.68),(0,0,1.68),.62)]:cam(label,loc,target,scale)
# Render a real combat pose (not a static placeholder).
scene.frame_set(1)
for pb in rig.pose.bones:
 pb.rotation_mode='XYZ'
 if pb.name=='upper_arm.R': pb.rotation_euler=(-1.05,0,0)
 elif pb.name=='forearm.R': pb.rotation_euler=(-.75,0,0)
 elif pb.name=='upper_arm.L': pb.rotation_euler=(.35,0,0)
 elif pb.name=='spine': pb.rotation_euler=(0,0,-.18)
scene.frame_set(1); bpy.context.view_layer.update()
cam('COMBAT_POSE',(2.8,-4.5,1.45),(0,0,1.02),2.15)

bpy.ops.object.select_all(action='DESELECT'); rig.select_set(True)
for ob in scene.objects:
 if ob.type=='MESH':ob.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.export_scene.gltf(filepath=args.out,export_format='GLB',use_selection=True,export_animations=True,export_skins=True,export_apply=True,export_yup=True)
print('NARUTO_BUILD_OK',args.out,'clips='+','.join(clips))
