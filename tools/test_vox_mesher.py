#!/usr/bin/env python3
import numpy as np
from vox_mesh import vox_array_to_scene

def run():
    one=np.zeros((1,1,1,4),dtype=float); one[0,0,0]=[1,0,0,1]
    scene,meta=vox_array_to_scene(one,"single.vox")
    assert meta["occupied_voxels"]==1 and meta["surface_quads"]==6 and meta["triangles"]==12
    assert np.allclose(scene.bounds,[[0,0,0],[1,1,1]])
    red=next(iter(scene.geometry.values())).visual.material
    assert np.allclose(red.baseColorFactor,[1.0,0.0,0.0,1.0])
    assert red.metallicFactor==0.0 and red.roughnessFactor==1.0 and red.alphaMode=="OPAQUE"
    normals=np.round(np.unique(np.round(np.vstack([m.face_normals for m in scene.geometry.values()]),5),axis=0),5)
    assert len(normals)==6
    two=np.zeros((2,1,1,4),dtype=float); two[:]=[1,0,0,1]
    scene2,meta2=vox_array_to_scene(two,"two.vox")
    assert meta2["surface_quads"]==6 and meta2["triangles"]==12
    assert np.allclose(scene2.bounds,[[0,0,0],[2,1,1]])
    two[1,0,0]=[0,1,0,1]
    _,meta3=vox_array_to_scene(two,"two-colors.vox")
    assert meta3["surface_quads"]==10 and meta3["triangles"]==20
    half=np.zeros((1,1,1,4),dtype=float); half[0,0,0]=[0,0,1,0.5]
    translucent,_=vox_array_to_scene(half,"translucent.vox")
    assert next(iter(translucent.geometry.values())).visual.material.alphaMode=="BLEND"
    print("VOX greedy mesher self-test passed: single voxel, merged cuboid, adjacent palette colors")
if __name__=="__main__": run()
