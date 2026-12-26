"""Greedy surface mesher for MidVoxIO RGBA voxel arrays.

Coordinates remain in raw array-axis voxel units. No Teardown axis, pivot, scale,
or world-transform conversion is applied here.
"""
from __future__ import annotations
import numpy as np
import trimesh
import struct
from trimesh.visual.texture import TextureVisuals
from trimesh.visual.material import PBRMaterial

def decode_vox_rotation(value):
    """Decode MagicaVoxel's 7-bit signed axis-permutation rotation (_r)."""
    try:
        code = int(str(value).strip(), 10)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid VOX _r rotation value: {value!r}") from exc
    if code < 0 or code > 127:
        raise ValueError(f"VOX _r must be a 7-bit value, got {code}")
    col0 = code & 0b11
    col1 = (code >> 2) & 0b11
    if col0 > 2 or col1 > 2 or col0 == col1:
        raise ValueError(f"Invalid VOX _r axis indices: {code}")
    col2 = ({0, 1, 2} - {col0, col1}).pop()
    columns = (col0, col1, col2)
    signs = ( -1 if code & 0b0010000 else 1,
              -1 if code & 0b0100000 else 1,
              -1 if code & 0b1000000 else 1 )
    matrix = np.zeros((3, 3), dtype=np.int64)
    for row, column in enumerate(columns):
        matrix[row, column] = signs[row]
    if round(float(np.linalg.det(matrix))) not in (-1, 1):
        raise ValueError(f"Invalid VOX _r matrix: {code}")
    return matrix


def _parse_vox_translation(value):
    if value is None or str(value).strip() == "":
        return np.zeros(3, dtype=np.float64)
    parts = str(value).split()
    if len(parts) != 3:
        raise ValueError(f"VOX _t must contain exactly three integers: {value!r}")
    try:
        values = [int(part, 10) for part in parts]
    except ValueError as exc:
        raise ValueError(f"Invalid VOX _t translation: {value!r}") from exc
    return np.asarray(values, dtype=np.float64)


def decode_vox_transform(attributes):
    """Return a candidate affine transform in raw VOX axes; pivot is intentionally unresolved."""
    attrs = attributes or {}
    rotation = decode_vox_rotation(attrs.get("_r", attrs.get("_frm_r", "4")))
    translation = _parse_vox_translation(attrs.get("_t", attrs.get("_frm_t")) )
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, :3] = rotation
    matrix[:3, 3] = translation
    return {
        "matrix_column_vector_raw_vox_axes": matrix.tolist(),
        "rotation_3x3": rotation.tolist(),
        "translation_raw_vox_units": translation.tolist(),
        "pivot_status": "unresolved_requires_source_engine_calibration",
        "axis_conversion_status": "not_applied",
        "scale_status": "not_encoded_by_standard_vox_nTRN",
    }


def compose_vox_transform_chain(transform_chain):
    """Compose static nTRN frame-0 transforms, returned chain must be child-to-root."""
    world = np.eye(4, dtype=np.float64)
    applied = []
    for node in reversed(transform_chain or []):
        if node.get("kind") != "nTRN":
            continue
        frames = node.get("frames") or []
        if len(frames) > 1:
            raise ValueError(
                f"Animated VOX transform node {node.get('node_id')} has {len(frames)} frames; "
                "static frame selection must be approved explicitly"
            )
        attrs = frames[0] if frames else node.get("attributes", {})
        decoded = decode_vox_transform(attrs)
        local = np.asarray(decoded["matrix_column_vector_raw_vox_axes"], dtype=np.float64)
        world = world @ local
        applied.append({
            "node_id": node.get("node_id"),
            "matrix_column_vector_raw_vox_axes": decoded["matrix_column_vector_raw_vox_axes"],
            "pivot_status": decoded["pivot_status"],
        })
    return {
        "matrix_column_vector_raw_vox_axes": world.tolist(),
        "applied_nodes_root_to_child": applied,
        "composition_status": "candidate_only_pivot_and_engine_semantics_unverified",
        "pivot_status": "unresolved_requires_source_engine_calibration",
        "axis_conversion_status": "not_applied",
    }


def _vox_string(data,pos):
    if pos<0 or pos+4>len(data):
        raise ValueError(f"truncated VOX string length field at offset {pos} of {len(data)} bytes")
    length=struct.unpack_from("<i",data,pos)[0]; pos+=4
    if length<0 or pos+length>len(data):
        raise ValueError(f"invalid VOX string length {length} at offset {pos-4}; buffer={len(data)} bytes")
    return data[pos:pos+length].decode("utf-8",errors="replace"),pos+length

def _vox_dict(data,pos):
    count=struct.unpack_from("<i",data,pos)[0]; pos+=4
    if count<0 or count>100000: raise ValueError("invalid VOX dictionary count")
    result={}
    for _ in range(count):
        key,pos=_vox_string(data,pos)
        value,pos=_vox_string(data,pos)
        result[key]=value
    return result,pos

def parse_vox_metadata(data):
    """Parse standard VOX scene nodes, palette and MATL dictionaries without changing geometry."""
    raw=bytes(data)
    result={"version":None,"chunk_counts":{},"dimensions":[],"voxel_count":None,
            "palette_rgba":[],"materials":[],"nodes":[],"layers":[],"errors":[]}
    if len(raw)<20 or raw[:4]!=b"VOX ":
        result["errors"].append("invalid VOX header"); return result
    result["version"]=struct.unpack_from("<I",raw,4)[0]
    def parse_chunk(cid,content):
        try:
            if cid=="SIZE" and len(content)>=12:
                result["dimensions"].append(list(struct.unpack_from("<III",content,0)))
            elif cid=="XYZI" and len(content)>=4:
                result["voxel_count"]=struct.unpack_from("<I",content,0)[0]
            elif cid=="RGBA" and len(content)>=1024:
                result["palette_rgba"]=[list(content[i:i+4]) for i in range(0,1024,4)]
            elif cid=="MATL":
                material_id=struct.unpack_from("<i",content,0)[0]
                props,_=_vox_dict(content,4)
                result["materials"].append({"id":material_id,"properties":props})
            elif cid=="nTRN":
                pos=0; node_id=struct.unpack_from("<i",content,pos)[0]; pos+=4
                attrs,pos=_vox_dict(content,pos)
                child=struct.unpack_from("<i",content,pos)[0]; pos+=4
                reserved=struct.unpack_from("<i",content,pos)[0]; pos+=4
                layer=struct.unpack_from("<i",content,pos)[0]; pos+=4
                frames=struct.unpack_from("<i",content,pos)[0]; pos+=4
                frame_attrs=[]
                for _ in range(max(0,frames)):
                    values,pos=_vox_dict(content,pos); frame_attrs.append(values)
                result["nodes"].append({"kind":"nTRN","id":node_id,"name":attrs.get("_name",attrs.get("name")),"attributes":attrs,"child":child,"layer":layer,"frames":frame_attrs})
            elif cid=="nGRP":
                pos=0; node_id=struct.unpack_from("<i",content,pos)[0]; pos+=4
                attrs,pos=_vox_dict(content,pos)
                count=struct.unpack_from("<i",content,pos)[0]; pos+=4
                children=list(struct.unpack_from("<"+"i"*count,content,pos)) if count>0 else []
                result["nodes"].append({"kind":"nGRP","id":node_id,"name":attrs.get("_name",attrs.get("name")),"attributes":attrs,"children":children})
            elif cid=="nSHP":
                pos=0; node_id=struct.unpack_from("<i",content,pos)[0]; pos+=4
                attrs,pos=_vox_dict(content,pos)
                count=struct.unpack_from("<i",content,pos)[0]; pos+=4
                models=[]
                for _ in range(max(0,count)):
                    model_id=struct.unpack_from("<i",content,pos)[0]; pos+=4
                    model_attrs,pos=_vox_dict(content,pos)
                    models.append({"model_id":model_id,"attributes":model_attrs})
                result["nodes"].append({"kind":"nSHP","id":node_id,"name":attrs.get("_name",attrs.get("name")),"attributes":attrs,"models":models})
            elif cid=="LAYR":
                pos=0; layer_id=struct.unpack_from("<i",content,pos)[0]; pos+=4
                attrs,pos=_vox_dict(content,pos)
                reserved=struct.unpack_from("<i",content,pos)[0] if pos+4<=len(content) else 0
                result["layers"].append({"id":layer_id,"attributes":attrs,"reserved":reserved})
        except Exception as exc:
            result["errors"].append(cid+": "+type(exc).__name__+": "+str(exc))
    def walk(start,end):
        pos=start
        while pos<end:
            if end-pos<12: raise ValueError("truncated VOX chunk header")
            cid=raw[pos:pos+4].decode("ascii",errors="replace")
            content_size,children_size=struct.unpack_from("<II",raw,pos+4)
            c0=pos+12; c1=c0+content_size; c2=c1+children_size
            if c2>end: raise ValueError("VOX chunk exceeds parent bounds: "+cid)
            result["chunk_counts"][cid]=result["chunk_counts"].get(cid,0)+1
            parse_chunk(cid,raw[c0:c1])
            if children_size: walk(c1,c2)
            pos=c2
    try:
        if raw[8:12]!=b"MAIN": raise ValueError("missing MAIN chunk")
        walk(8,len(raw))
    except Exception as exc:
        result["errors"].append(type(exc).__name__+": "+str(exc))
    return result

def _slice2d(grid,axis,layer,u,v):
    plane=np.take(grid,layer,axis=axis)
    remaining=[x for x in range(3) if x!=axis]
    if remaining==[u,v]: return plane
    if remaining==[v,u]: return plane.T
    raise AssertionError("Unexpected 2D slice axes")

def _rectangles(mask):
    """Yield maximal same-id rectangles, skipping empty runs by vectorized row scans."""
    h,w=mask.shape
    for row in range(h):
        columns=np.flatnonzero(mask[row]>=0)
        index=0
        while index<len(columns):
            col=int(columns[index])
            color=int(mask[row,col])
            if color<0:
                index+=1
                continue
            width=1
            while col+width<w and mask[row,col+width]==color:
                width+=1
            height=1
            while row+height<h and np.all(mask[row+height,col:col+width]==color):
                height+=1
            mask[row:row+height,col:col+width]=-1
            yield row,col,height,width,color
            index=int(np.searchsorted(columns,col+width,side="left"))

def _number(properties,key,default):
    try: return float(properties.get(key,default))
    except (TypeError,ValueError): return float(default)

def _pbr_material(color,properties,identifier):
    props=properties or {}
    kind=props.get("_type","_diffuse")
    roughness=float(np.clip(_number(props,"_rough",1.0),0.0,1.0))
    metallic_default=1.0 if kind=="_metal" else 0.0
    metallic=float(np.clip(_number(props,"_metal",metallic_default),0.0,1.0))
    alpha=float(np.clip(_number(props,"_alpha",props.get("_trans",float(color[3])/255.0)),0.0,1.0))
    if kind=="_glass" and "_alpha" not in props and "_trans" not in props:
        alpha=0.5
    alpha_mode="BLEND" if alpha<0.999 or kind in ("_glass","_blend") else "OPAQUE"
    emissive=[0.0,0.0,0.0]
    if kind=="_emit":
        emissive=[float(color[0])/255.0,float(color[1])/255.0,float(color[2])/255.0]
    material=PBRMaterial(name=f"vox_{identifier:03d}_{kind}",
        baseColorFactor=[float(color[0])/255.0,float(color[1])/255.0,float(color[2])/255.0,alpha],
        metallicFactor=metallic,roughnessFactor=roughness,emissiveFactor=emissive,alphaMode=alpha_mode)
    return material,{"id":int(identifier),"type":kind,"properties":dict(props),
        "pbr":{"metallic":metallic,"roughness":roughness,"alpha":alpha,"alpha_mode":alpha_mode,"emissive_factor":emissive}}

def _scene_from_grid(color_grid,color_map,material_map,source_name,unit_note):
    occupied=color_grid>=0
    if not occupied.any(): raise ValueError("VOX grid contains no occupied voxels")
    used_ids=[int(x) for x in np.unique(color_grid[occupied])]
    per_color={i:{"vertices":[],"faces":[]} for i in used_ids}
    quads=0
    shape=color_grid.shape
    for axis in range(3):
        u=(axis+1)%3
        v=(axis+2)%3
        for direction in (-1,1):
            for layer in range(shape[axis]):
                current=_slice2d(color_grid,axis,layer,u,v)
                neighbor_index=layer+direction
                if 0<=neighbor_index<shape[axis]:
                    neighbor=_slice2d(color_grid,axis,neighbor_index,u,v)
                    exposed=(current>=0)&(neighbor<0)
                else:
                    exposed=current>=0
                mask=np.where(exposed,current,-1).astype(np.int32,copy=True)
                plane=float(layer+1 if direction>0 else layer)
                for row,col,height,width,color_id in _rectangles(mask):
                    p0=np.zeros(3,dtype=float); p0[axis]=plane; p0[u]=row; p0[v]=col
                    p1=p0.copy(); p1[u]+=height
                    p2=p1.copy(); p2[v]+=width
                    p3=p0.copy(); p3[v]+=width
                    data=per_color[color_id]
                    base=len(data["vertices"])
                    data["vertices"].extend([p0,p1,p2,p3])
                    if direction>0:
                        data["faces"].extend([[base,base+1,base+2],[base,base+2,base+3]])
                    else:
                        data["faces"].extend([[base,base+2,base+1],[base,base+3,base+2]])
                    quads+=1
    scene=trimesh.Scene()
    material_rows=[]
    for color_id in used_ids:
        data=per_color[color_id]
        if not data["faces"]: continue
        color=np.asarray(color_map[color_id],dtype=np.uint8)
        props=material_map.get(color_id,{})
        mesh=trimesh.Trimesh(vertices=np.asarray(data["vertices"],dtype=float),
                             faces=np.asarray(data["faces"],dtype=np.int64),process=False)
        material,material_row=_pbr_material(color,props,color_id)
        mesh.visual=TextureVisuals(uv=np.zeros((len(mesh.vertices),2),dtype=float),material=material)
        node=f"palette_{color_id:03d}"
        scene.add_geometry(mesh,geom_name=node,node_name=node)
        material_rows.append(material_row)
    metadata={"source":source_name,"array_shape":list(shape),"occupied_voxels":int(occupied.sum()),
              "palette_materials":len(used_ids),"surface_quads":quads,"triangles":quads*2,
              "bounds_voxel_units":scene.bounds.tolist(),"materials_used":material_rows,
              "coordinate_axes":"raw MidVoxIO array axes; unverified against Teardown",
              "unit":unit_note,
              "material_limitations":"PBR mapping uses explicit MATL _type, _rough, _metal, _alpha and _trans values. _spec, _ior, _ri, _g, _d, _att and _flux remain raw metadata and require source-engine validation; _emit uses palette RGB as emissiveFactor without flux scaling."}
    scene.metadata.update(metadata)
    return scene,metadata

def vox_array_to_scene(array,source_name="unnamed.vox"):
    arr=np.asarray(array)
    if arr.ndim!=4 or arr.shape[-1]<4:
        raise ValueError(f"Expected RGBA voxel array [X,Y,Z,4+], got {arr.shape}")
    rgba=np.rint(np.clip(arr[...,:4],0.0,1.0)*255.0).astype(np.uint8)
    occupied=rgba[...,3]>0
    if not occupied.any(): raise ValueError("VOX array contains no occupied voxels")
    palette,inverse=np.unique(rgba[occupied],axis=0,return_inverse=True)
    color_grid=np.full(arr.shape[:3],-1,dtype=np.int32)
    color_grid[occupied]=inverse
    color_map={i:palette[i] for i in range(len(palette))}
    return _scene_from_grid(color_grid,color_map,{},source_name,"voxel units; physical voxel size unverified")

def vox_index_array_to_scene(index_grid,palette,materials,source_name="unnamed.vox"):
    """Build geometry from raw XYZI palette indices so duplicate RGB entries retain distinct MATL."""
    grid=np.asarray(index_grid)
    if grid.ndim!=3: raise ValueError(f"Expected 3D palette-index grid, got {grid.shape}")
    grid_i=grid.astype(np.int32,copy=False)
    color_grid=np.where(grid_i>0,grid_i,-1).astype(np.int32,copy=False)
    palette_values=np.asarray(palette,dtype=np.uint8)
    color_map={i+1:palette_values[i] for i in range(len(palette_values))}
    material_map={int(k):dict(v) for k,v in materials.items()}
    missing=sorted(int(i) for i in np.unique(color_grid[color_grid>=0]) if int(i) not in color_map)
    if missing: raise ValueError(f"VOX palette indices missing RGBA entries: {missing[:16]}")
    return _scene_from_grid(color_grid,color_map,material_map,source_name,
                            "raw VOX voxel units; physical voxel size unverified")



def vox_models_to_scenes(data, source_name="unnamed.vox"):
    """Build raw-axis local meshes for every VOX model reference; never applies scene transforms."""
    from collections import defaultdict
    report = parse_vox_scene_graph(data)
    if report["errors"]:
        raise ValueError("Invalid VOX scene graph: " + "; ".join(report["errors"][:8]))
    if not report["palette_rgba"]:
        raise ValueError("VOX has no RGBA palette; refusing to invent material colors")
    palette = np.asarray(report["palette_rgba"], dtype=np.uint8)
    material_map = {int(row["id"]): dict(row["properties"]) for row in report["materials"]}
    references = defaultdict(list)
    for row in report["model_nodes"]:
        references[int(row["model_id"])].append(row)
    results = []
    for model in report["models"]:
        dims = tuple(int(v) for v in model["size"])
        if len(dims) != 3 or any(v <= 0 for v in dims):
            raise ValueError(f"Invalid VOX model dimensions: {dims}")
        grid = np.zeros(dims, dtype=np.uint16)
        voxels = np.asarray(model["voxels"], dtype=np.uint8)
        if voxels.ndim != 2 or voxels.shape[1] != 4:
            raise ValueError("Invalid VOX XYZI record shape")
        if len(voxels):
            coords = voxels[:, :3].astype(np.int64)
            colors = voxels[:, 3].astype(np.int64)
            if np.any(colors < 1) or np.any(colors > len(palette)):
                raise ValueError(f"VOX model {model['model_id']} uses palette indices outside 1..{len(palette)}")
            if np.any(coords < 0) or np.any(coords >= np.asarray(dims)):
                raise ValueError(f"VOX model {model['model_id']} contains out-of-bounds coordinates")
            grid[coords[:, 0], coords[:, 1], coords[:, 2]] = colors.astype(np.uint16)
        scene, metadata = vox_index_array_to_scene(
            grid, palette, material_map, f"{source_name}#model_{model['model_id']}")
        rows = references.get(int(model["model_id"])) or [{
            "object_name": f"model_{model['model_id']}", "shape_node_id": None,
            "transform_chain": []}]
        for reference in rows:
            local_scene = scene.copy()
            local_scene.metadata.update({
                "shape_node_id": reference.get("shape_node_id"),
                "object_name": reference.get("object_name") or f"model_{model['model_id']}",
                "transform_chain_raw": reference.get("transform_chain", []),
                "transform_candidate_raw_vox_axes": reference.get("transform_candidate"),
                "transform_policy": "local voxel geometry only; no translation, rotation, pivot, layer visibility, or axis conversion applied",
                "world_transform_approved": False,
            })
            results.append({
                "model_id": int(model["model_id"]),
                "object_name": local_scene.metadata["object_name"],
                "scene": local_scene,
                "metadata": dict(local_scene.metadata),
                "transform_chain_raw": reference.get("transform_chain", []),
                "transform_candidate_raw_vox_axes": reference.get("transform_candidate"),
            })
    if not results:
        raise ValueError("VOX archive contains no meshable model references")
    return results

def parse_vox_scene_graph(data):
    """Read raw VOX model records and scene graph. Preserve transforms; do not apply them."""
    raw=bytes(data)
    if len(raw)<20 or raw[:4]!=b"VOX " or raw[8:12]!=b"MAIN":
        raise ValueError("invalid VOX header or MAIN chunk")
    result={"version":struct.unpack_from("<I",raw,4)[0],"models":[],"nodes":[],
            "layers":[],"materials":[],"palette_rgba":[],"errors":[],"warnings":[]}
    def read_chunk(pos,end):
        if end-pos<12: raise ValueError("truncated chunk header")
        cid=raw[pos:pos+4].decode("ascii",errors="replace")
        content_size,children_size=struct.unpack_from("<II",raw,pos+4)
        c0=pos+12; c1=c0+content_size; c2=c1+children_size
        if c2>end: raise ValueError("chunk exceeds parent bounds: "+cid)
        return cid,c0,c1,c2
    def parse_dict(buf,pos,end):
        if pos+4>end: raise ValueError("truncated dictionary")
        count=struct.unpack_from("<i",buf,pos)[0]; pos+=4
        if count<0 or count>100000: raise ValueError("invalid dictionary count")
        out={}
        for _ in range(count):
            key,pos=_vox_string(buf,pos)
            value,pos=_vox_string(buf,pos)
            out[key]=value
            if pos>end: raise ValueError("dictionary exceeds chunk")
        return out,pos
    def add_node(kind,content):
        pos=0
        if len(content)<4: raise ValueError("short "+kind+" node")
        node_id=struct.unpack_from("<i",content,pos)[0]; pos+=4
        attrs,pos=parse_dict(content,pos,len(content))
        node={"kind":kind,"id":node_id,"name":attrs.get("_name"),"attributes":attrs}
        if kind=="nTRN":
            if pos+16>len(content): raise ValueError("short nTRN")
            child,reserved,layer,frame_count=struct.unpack_from("<iiii",content,pos); pos+=16
            frames=[]
            if frame_count<0 or frame_count>10000: raise ValueError("invalid nTRN frame count")
            for _ in range(frame_count):
                frame,pos=parse_dict(content,pos,len(content)); frames.append(frame)
            node.update({"child":child,"reserved":reserved,"layer":layer,"frames":frames})
        elif kind=="nGRP":
            if pos+4>len(content): raise ValueError("short nGRP")
            count=struct.unpack_from("<i",content,pos)[0]; pos+=4
            if count<0 or count>100000 or pos+4*count>len(content): raise ValueError("invalid nGRP children")
            node["children"]=list(struct.unpack_from("<"+"i"*count,content,pos)) if count else []
        elif kind=="nSHP":
            if pos+4>len(content): raise ValueError("short nSHP")
            count=struct.unpack_from("<i",content,pos)[0]; pos+=4
            if count<0 or count>10000: raise ValueError("invalid nSHP model count")
            models=[]
            for _ in range(count):
                if pos+4>len(content): raise ValueError("short nSHP model id")
                model_id=struct.unpack_from("<i",content,pos)[0]; pos+=4
                model_attrs,pos=parse_dict(content,pos,len(content))
                models.append({"model_id":model_id,"attributes":model_attrs})
            node["models"]=models
        result["nodes"].append(node)
    def walk(start,end):
        pos=start; pending_size=None
        while pos<end:
            cid,c0,c1,c2=read_chunk(pos,end); content=raw[c0:c1]
            if cid=="SIZE":
                if len(content)<12: raise ValueError("short SIZE")
                pending_size=list(struct.unpack_from("<III",content,0))
            elif cid=="XYZI":
                if len(content)<4: raise ValueError("short XYZI")
                count=struct.unpack_from("<I",content,0)[0]
                if len(content)!=4+count*4: raise ValueError("XYZI count does not match chunk size")
                voxels=np.frombuffer(content, dtype=np.uint8, offset=4).reshape((-1,4)).copy()
                if pending_size is None:
                    result["errors"].append("XYZI without preceding SIZE")
                else:
                    dims=pending_size
                    if voxels.size and np.any(voxels[:,:3]>=np.asarray(dims,dtype=np.uint16)):
                        result["errors"].append("XYZI coordinate outside SIZE dimensions")
                    result["models"].append({"model_id":len(result["models"]),"size":dims,
                        "voxel_count":int(count),"voxels":voxels})
                pending_size=None
            elif cid=="RGBA":
                if len(content)>=1024:
                    result["palette_rgba"]=[list(content[i:i+4]) for i in range(0,1024,4)]
                else: result["errors"].append("short RGBA palette")
            elif cid=="MATL":
                if len(content)<4: raise ValueError("short MATL")
                material_id=struct.unpack_from("<i",content,0)[0]
                props,_=parse_dict(content,4,len(content))
                result["materials"].append({"id":material_id,"properties":props})
            elif cid in ("nTRN","nGRP","nSHP"):
                add_node(cid,content)
            elif cid=="LAYR":
                if len(content)<4: raise ValueError("short LAYR")
                layer_id=struct.unpack_from("<i",content,0)[0]
                attrs,p=parse_dict(content,4,len(content))
                result["layers"].append({"id":layer_id,"attributes":attrs})
            elif cid not in ("MAIN","PACK","IMAP","MATT","META","NOTE","rOBJ","rCAM"):
                result["warnings"].append("uninterpreted chunk: "+cid)
            if c2>c1: walk(c1,c2)
            pos=c2
    try:
        walk(8,len(raw))
    except Exception as exc:
        result["errors"].append(type(exc).__name__+": "+str(exc))
    ids=[n["id"] for n in result["nodes"]]
    if len(ids)!=len(set(ids)): result["errors"].append("duplicate scene node ids")
    by_id={n["id"]:n for n in result["nodes"]}
    edges={}
    for node in result["nodes"]:
        if node["kind"]=="nTRN": edges[node["id"]]=[node["child"]]
        elif node["kind"]=="nGRP": edges[node["id"]]=node["children"]
        else: edges[node["id"]]=[]
    for node_id,children in edges.items():
        for child in children:
            if child not in by_id: result["errors"].append(f"node {node_id} references missing child {child}")
    referenced={child for children in edges.values() for child in children}
    roots=[node_id for node_id in ids if node_id not in referenced]
    color={}; cycles=[]
    def visit(node_id,path):
        state=color.get(node_id,0)
        if state==1:
            cycles.append(path+[node_id]); return
        if state==2:return
        color[node_id]=1
        for child in edges.get(node_id,[]):
            if child in by_id: visit(child,path+[node_id])
        color[node_id]=2
    for node_id in ids: visit(node_id,[])
    if cycles: result["errors"].append("scene graph cycle(s): "+repr(cycles[:3]))
    model_ids={m["model_id"] for m in result["models"]}
    for node in result["nodes"]:
        if node["kind"]=="nSHP":
            for model in node["models"]:
                if model["model_id"] not in model_ids:
                    result["errors"].append(f"nSHP {node['id']} references missing model {model['model_id']}")
    layer_ids={x["id"] for x in result["layers"]}
    for node in result["nodes"]:
        if node["kind"]=="nTRN" and node["layer"] not in layer_ids and node["layer"]!=-1:
            result["warnings"].append(f"nTRN {node['id']} references unknown layer {node['layer']}")
    parent_by_child={}
    for parent_id,children in edges.items():
        for child_id in children:
            parent_by_child.setdefault(child_id,[]).append(parent_id)
    model_nodes=[]
    for shape in result["nodes"]:
        if shape["kind"]!="nSHP":
            continue
        chain=[]; current=shape["id"]; seen=set()
        while parent_by_child.get(current):
            parent_id=parent_by_child[current][0]
            if parent_id in seen: break
            seen.add(parent_id)
            parent=by_id[parent_id]
            chain_row = {"node_id":parent_id,"kind":parent["kind"],"name":parent.get("name"),
                         "attributes":parent.get("attributes",{}),
                         "frames":parent.get("frames",[])}
            if parent["kind"] == "nTRN":
                frames = parent.get("frames") or []
                if len(frames) <= 1:
                    try:
                        frame_attrs = frames[0] if frames else parent.get("attributes", {})
                        chain_row["decoded_transform_candidate"] = decode_vox_transform(frame_attrs)
                    except ValueError as exc:
                        result["errors"].append(f"nTRN {parent_id}: {exc}")
                else:
                    chain_row["decoded_transform_candidate"] = {
                        "status": "animated_frames_require_explicit_frame_selection",
                        "frame_count": len(frames)
                    }
            chain.append(chain_row)
            current=parent_id
        nearest_name=next((x["name"] for x in chain if x["kind"]=="nTRN" and x.get("name")),None)
        for model in shape.get("models",[]):
            model_nodes.append({"shape_node_id":shape["id"],"model_id":model["model_id"],
                "object_name":nearest_name or shape.get("name") or f"nSHP_{shape['id']}",
                "transform_chain":chain,
                "transform_candidate": compose_vox_transform_chain(chain)})
    result["model_nodes"]=model_nodes
    result["scene_graph"]={"roots":roots,"edges":edges,"node_count":len(ids),"cycle_count":len(cycles),
        "hierarchy_valid":not any("references missing child" in x or "cycle" in x for x in result["errors"])}
    result["transform_policy"]="parsed only; no translation, rotation, pivot, layer visibility, or axis conversion applied"
    return result
