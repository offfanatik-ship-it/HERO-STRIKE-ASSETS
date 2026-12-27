#!/usr/bin/env python3
"""Build a runtime-loadable Godot map package from the stage-1 intermediate JSON."""
import argparse, collections, hashlib, json, math, re, struct, zipfile, subprocess
from pathlib import Path

IDENTITY=((1,0,0),(0,1,0),(0,0,1))
def mat_vec(m,v): return tuple(sum(m[r][c]*v[c] for c in range(3)) for r in range(3))
def mat_mul(a,b): return tuple(tuple(sum(a[r][k]*b[k][c] for k in range(3)) for c in range(3)) for r in range(3))
def add(a,b): return tuple(a[i]+b[i] for i in range(3))
def axis_map(v): return (v[0],v[2],-v[1])
def clean_name(s): return (re.sub(r'[^A-Za-z0-9_.-]+','_',str(s)).strip('_.')[:60] or 'object')
def parse_vec(raw,default=(0.0,0.0,0.0)):
    if raw is None:return tuple(float(x) for x in default)
    vals=[float(x) for x in str(raw).split()]
    if len(vals)!=3 or not all(math.isfinite(x) for x in vals):raise ValueError(f'Invalid vec3: {raw!r}')
    return tuple(vals)
def local_node_transform(node):
    frame=(node.get('frames') or [{}])[0]
    return tuple(tuple(float(x) for x in row) for row in frame.get('rotation_matrix_3x3',IDENTITY)),parse_vec(frame.get('_t'))
def find_shapes(model_file,target_object):
    nodes=model_file.get('nodes',[]);by_id={n['node_id']:n for n in nodes}
    if not nodes:
        if target_object:raise ValueError(f'object {target_object!r} requested but VOX has no scene graph')
        return [(0,IDENTITY,(0.0,0.0,0.0))]
    found=[]
    def walk(node_id,parent_r,parent_t,trail=()):
        if node_id in trail:raise ValueError(f'VOX node cycle at {node_id}')
        n=by_id.get(node_id)
        if n is None:raise ValueError(f'VOX node {node_id} missing')
        nr,nt=local_node_transform(n) if n['type']=='nTRN' else (IDENTITY,(0.0,0.0,0.0))
        wr=mat_mul(parent_r,nr);wt=add(mat_vec(parent_r,nt),parent_t)
        if n['type']=='nTRN':walk(n['child_node_id'],wr,wt,trail+(node_id,))
        elif n['type']=='nGRP':
            for child in n['child_node_ids']:walk(child,wr,wt,trail+(node_id,))
        elif n['type']=='nSHP':
            for item in n['models']:found.append((int(item['model_id']),wr,wt))
    if target_object:
        matches=[n for n in nodes if n['type']=='nTRN' and n.get('attributes',{}).get('_name')==target_object]
        if not matches:raise ValueError(f'Named VOX object not found: {target_object!r}')
        for n in matches:
            # Named-object selection ignores the node translation but keeps its packed rotation.
            target_r,_=local_node_transform(n)
            walk(n['child_node_id'],target_r,(0.0,0.0,0.0),(n['node_id'],))
    else:
        referenced=set()
        for n in nodes:
            if n['type']=='nTRN':referenced.add(n['child_node_id'])
            elif n['type']=='nGRP':referenced.update(n['child_node_ids'])
        for root in [n['node_id'] for n in nodes if n['node_id'] not in referenced]:
            walk(root,IDENTITY,(0.0,0.0,0.0))
    if not found:raise ValueError(f'No shape models found for object={target_object!r}')
    return found
def palette_for(model_file):
    palette=model_file.get('palette')
    if palette:return palette
    chunks=model_file.get('palette_chunks',[])
    if not chunks:raise ValueError('VOX file has no decoded or raw palette')
    raw=bytes.fromhex(chunks[0]['raw_hex'])
    if len(raw)%4:raise ValueError(f'Invalid RGBA palette byte count: {len(raw)}')
    return [list(raw[i:i+4]) for i in range(0,len(raw),4)]
def write_vxin(path,model_file,target_object):
    shapes=find_shapes(model_file,target_object);palette=palette_for(model_file)
    with open(path,'wb') as f:
        f.write(struct.pack('<I',len(shapes)))
        for model_id,r,t in shapes:
            models=model_file.get('models',[])
            if model_id<0 or model_id>=len(models):raise ValueError(f'VOX model id out of range: {model_id}')
            model=models[model_id]
            f.write(struct.pack('<3I',*model['size']))
            f.write(struct.pack('<12f',*(sum((list(row) for row in r),[])+list(t))))
            f.write(struct.pack('<I',len(palette)))
            for color in palette:f.write(struct.pack('<4B',*color))
            voxels=model['voxels'];f.write(struct.pack('<I',len(voxels)))
            for voxel in voxels:f.write(struct.pack('<4B',*voxel))
def build_variant_file(model_file,target_object,input_path,output_path,mesher):
    write_vxin(input_path,model_file,target_object)
    subprocess.run([mesher,input_path,output_path],check=True,capture_output=True,text=True)
def write_glb_from_hsm(hsm_path,glb_path,mesh_name):
    with open(hsm_path,'rb') as f:
        header=f.read(36)
        if len(header)!=36 or header[:4]!=b'HSM1':raise ValueError('Bad HSM header')
        vertex_count,index_count=struct.unpack('<II',header[4:12]);bounds=struct.unpack('<6f',header[12:36]);raw=f.read()
    expected=vertex_count*40+index_count*4
    if len(raw)!=expected:raise ValueError(f'HSM byte length mismatch: {len(raw)} != {expected}')
    pos_len=vertex_count*12;normal_len=vertex_count*12;color_len=vertex_count*16;index_len=index_count*4
    views=[
      {'buffer':0,'byteOffset':0,'byteLength':pos_len,'target':34962},
      {'buffer':0,'byteOffset':pos_len,'byteLength':normal_len,'target':34962},
      {'buffer':0,'byteOffset':pos_len+normal_len,'byteLength':color_len,'target':34962},
      {'buffer':0,'byteOffset':pos_len+normal_len+color_len,'byteLength':index_len,'target':34963}]
    doc={'asset':{'version':'2.0','generator':'HERO STRIKE Widestreet stage-2 converter'},
      'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':mesh_name,'mesh':0}],
      'meshes':[{'name':mesh_name,'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'COLOR_0':2},'indices':3,'material':0,'mode':4}]}],
      'materials':[{'name':'VOX vertex colors','pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0,'roughnessFactor':1}}],
      'buffers':[{'byteLength':len(raw)}],'bufferViews':views,
      'accessors':[{'bufferView':0,'componentType':5126,'count':vertex_count,'type':'VEC3','min':list(bounds[:3]),'max':list(bounds[3:])},
       {'bufferView':1,'componentType':5126,'count':vertex_count,'type':'VEC3'},
       {'bufferView':2,'componentType':5126,'count':vertex_count,'type':'VEC4'},
       {'bufferView':3,'componentType':5125,'count':index_count,'type':'SCALAR'}]}
    js=json.dumps(doc,separators=(',',':')).encode('utf-8');js+=b' '*((4-len(js)%4)%4);raw+=b'\0'*((4-len(raw)%4)%4)
    total=12+8+len(js)+8+len(raw)
    with open(glb_path,'wb') as out:
        out.write(struct.pack('<III',0x46546C67,2,total))
        out.write(struct.pack('<II',len(js),0x4E4F534A));out.write(js)
        out.write(struct.pack('<II',len(raw),0x004E4942));out.write(raw)
    return vertex_count,index_count
def safe_id(path,obj):return hashlib.sha1((path+'\0'+obj).encode('utf-8')).hexdigest()[:16]
def quat_rotate(q,v):
    x,y,z,w=q;vx,vy,vz=v
    tx=2.0*(y*vz-z*vy);ty=2.0*(z*vx-x*vz);tz=2.0*(x*vy-y*vx)
    return (vx+w*tx+(y*tz-z*ty),vy+w*ty+(z*tx-x*tz),vz+w*tz+(x*ty-y*tx))
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('intermediate_json');ap.add_argument('--output-dir',required=True)
    ap.add_argument('--map-id',default='widestreet-warface-voxel');ap.add_argument('--mesher',required=True)
    args=ap.parse_args();source=json.load(open(args.intermediate_json,encoding='utf-8'))
    out=Path(args.output_dir);meshes_dir=out/'meshes';meshes_dir.mkdir(parents=True,exist_ok=True)
    model_data=source['models'];placements=source['model_placements'];variants={}
    for placement in placements:
        key=(placement['model_path'],str(placement.get('attributes',{}).get('object') or ''))
        variants.setdefault(key,None)
    variant_report=[]
    for path,obj in sorted(variants):
        if path not in model_data:raise ValueError(f'Model data missing: {path}')
        mesh_id=safe_id(path,obj);hsm_path=out/(mesh_id+'.hsm');glb_path=meshes_dir/(mesh_id+'.glb');input_path=out/(mesh_id+'.vxin')
        build_variant_file(model_data[path],obj,input_path,hsm_path,args.mesher);input_path.unlink(missing_ok=True)
        vertex_count,index_count=write_glb_from_hsm(hsm_path,glb_path,clean_name(obj or Path(path).stem));hsm_path.unlink(missing_ok=True)
        variants[(path,obj)]={'mesh_id':mesh_id,'file':'meshes/'+mesh_id+'.glb','vertices':vertex_count,'triangles':index_count//3,'source_model':path,'object':obj or None,'bytes':glb_path.stat().st_size}
        variant_report.append(variants[(path,obj)])
    map_placements=[]
    for idx,placement in enumerate(placements):
        path=placement['model_path'];obj=str(placement.get('attributes',{}).get('object') or '');variant=variants[(path,obj)]
        tr=placement['source_world_transform'];pos=tr['pos'];quat=tr['rot_quaternion_xyzw']
        map_placements.append({'name':f'object_{idx:04d}','mesh_id':variant['mesh_id'],'position':pos,'rotation_xyzw':quat,
          'scale':float(placement['model_scale']) if placement.get('model_scale') is not None else 1.0,
          'source_xml':placement['source_xml'],'source_tag':placement['source_tag'],'source_object':obj or None})
    map_boxes=[]
    for idx,box in enumerate(x for x in source.get('placements',[]) if x.get('kind')=='voxbox'):
        attrs=box.get('attributes',{});size=parse_vec(attrs.get('size'))
        if any(v<=0 or v>5000 for v in size):raise ValueError(f'Invalid voxbox size: {size}')
        tr=box['source_world_transform'];quat=tr['rot_quaternion_xyzw'];half=tuple(v*0.05 for v in size)
        center=add(tuple(tr['pos']),quat_rotate(quat,half))
        map_boxes.append({'name':f'voxbox_{idx:04d}','position':center,'rotation_xyzw':quat,'size_m':[v*0.1 for v in size],
          'source_material':attrs.get('material'),'source_xml':box.get('source')})
    missing=collections.Counter(x['ref'] for x in source.get('external_dependencies',[]))
    map_data={'format':'hero-strike-runtime-map-v1','id':args.map_id,'title':'Widestreet — Warface Voxel',
      'coordinate_system':'Godot/Teardown: X right, Y up, forward -Z','voxel_size_m':0.1,
      'mesh_files':{v['mesh_id']:v['file'] for v in variants.values()},'placements':map_placements,'boxes':map_boxes,
      'missing_external_dependencies':[{'ref':k,'references':v} for k,v in sorted(missing.items())]}
    (out/'map.json').write_text(json.dumps(map_data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    manifest={'schema_version':1,'id':args.map_id,'title':'Widestreet — Warface Voxel','version':'2.0.0-stage2',
      'format':'zip','map_format':'hero-strike-runtime-map-v1','map_file':'map.json','scene_file':'map.json',
      'mesh_count':len(variants),'placement_count':len(map_placements),'voxbox_count':len(map_boxes)}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    report={'status':'built','map_id':args.map_id,'unique_mesh_variants':len(variants),'placements':len(map_placements),
      'voxbox_primitives':len(map_boxes),'vertices':sum(v['vertices'] for v in variant_report),
      'triangles':sum(v['triangles'] for v in variant_report),'mesh_bytes':sum(v['bytes'] for v in variant_report),
      'external_dependencies':map_data['missing_external_dependencies'],'variants':variant_report}
    (out/'map-build-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='variants'},ensure_ascii=False))
    zip_path=out.parent/'widestreet-godot-stage2.zip'
    with zipfile.ZipFile(zip_path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for file in sorted(out.rglob('*')):
            if file.is_file():z.write(file,file.relative_to(out).as_posix())
    print('PACKAGE=',zip_path,'BYTES=',zip_path.stat().st_size)
if __name__=='__main__':main()
