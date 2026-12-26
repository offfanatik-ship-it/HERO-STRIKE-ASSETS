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

def _vox_string(data,pos):
    length=struct.unpack_from("<i",data,pos)[0]; pos+=4
    if length<0 or pos+length>len(data): raise ValueError("invalid VOX string length")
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
    per_color={i:{"vertices":[],"faces":[]} for i in range(len(palette))}
    quads=0
    shape=arr.shape[:3]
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
                    verts=[p0,p1,p2,p3]
                    data=per_color[color_id]
                    base=len(data["vertices"])
                    data["vertices"].extend(verts)
                    if direction>0:
                        data["faces"].extend([[base,base+1,base+2],[base,base+2,base+3]])
                    else:
                        data["faces"].extend([[base,base+2,base+1],[base,base+3,base+2]])
                    quads+=1
    scene=trimesh.Scene()
    for color_id,color in enumerate(palette):
        data=per_color[color_id]
        if not data["faces"]: continue
        mesh=trimesh.Trimesh(vertices=np.asarray(data["vertices"],dtype=float),
                             faces=np.asarray(data["faces"],dtype=np.int64),process=False)
        alpha=int(color[3])
        material=PBRMaterial(name=f"vox_palette_{color_id:03d}",
            baseColorFactor=[float(color[0])/255.0,float(color[1])/255.0,float(color[2])/255.0,float(alpha)/255.0],
            metallicFactor=0.0,roughnessFactor=1.0,
            alphaMode="OPAQUE" if alpha==255 else "BLEND")
        mesh.visual=TextureVisuals(uv=np.zeros((len(mesh.vertices),2),dtype=float),material=material)
        node=f"palette_{color_id:03d}"
        scene.add_geometry(mesh,geom_name=node,node_name=node)
    metadata={"source":source_name,"array_shape":list(shape),"occupied_voxels":int(occupied.sum()),
              "palette_rgba":[x.tolist() for x in palette],"palette_materials":len(palette),
              "surface_quads":quads,"triangles":quads*2,"bounds_voxel_units":scene.bounds.tolist(),
              "coordinate_axes":"raw MidVoxIO array axes; unverified against Teardown",
              "unit":"voxel units; physical voxel size unverified",
              "material_limitations":"Base color, alpha mode, metallic=0 and roughness=1 only; Teardown MATL emissive/metal/glass semantics not yet mapped."}
    scene.metadata.update(metadata)
    return scene,metadata
