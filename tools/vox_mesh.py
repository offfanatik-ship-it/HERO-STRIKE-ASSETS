"""Greedy surface mesher for MidVoxIO RGBA voxel arrays.

Coordinates remain in raw array-axis voxel units. No Teardown axis, pivot, scale,
or world-transform conversion is applied here.
"""
from __future__ import annotations
import numpy as np
import trimesh
from trimesh.visual.texture import TextureVisuals
from trimesh.visual.material import PBRMaterial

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
