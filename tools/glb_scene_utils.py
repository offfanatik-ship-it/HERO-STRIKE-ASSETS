"""Scene-graph-aware GLB geometry helpers. All node transforms are baked into mesh copies."""
from __future__ import annotations
from typing import Callable, Iterable
import numpy as np
import trimesh

def transformed_meshes(scene: trimesh.Scene):
    """Return one world-space mesh per geometry node, including repeated instances."""
    if isinstance(scene, trimesh.Trimesh):
        return [("root", scene.copy())]
    result=[]
    nodes=list(scene.graph.nodes_geometry)
    for index,node in enumerate(nodes):
        transform, geometry_name=scene.graph[node]
        geometry=scene.geometry[geometry_name]
        if not isinstance(geometry,trimesh.Trimesh):
            continue
        mesh=geometry.copy()
        mesh.apply_transform(np.asarray(transform,dtype=float))
        result.append((str(node),mesh))
    if not result:
        for index,(name,geometry) in enumerate(scene.geometry.items()):
            if isinstance(geometry,trimesh.Trimesh):
                result.append((str(name),geometry.copy()))
    if not result:
        raise ValueError("Scene contains no triangle geometry nodes")
    return result

def mesh_bounds(meshes):
    """Union bounds of already-transformed meshes."""
    bounds=[mesh.bounds for _,mesh in meshes if len(mesh.vertices)]
    if not bounds:
        raise ValueError("No non-empty meshes")
    return np.vstack((np.min([b[0] for b in bounds],axis=0),np.max([b[1] for b in bounds],axis=0)))

def assert_scene_bounds(scene,meshes,atol=1e-5):
    expected=np.asarray(scene.bounds,dtype=float)
    actual=mesh_bounds(meshes)
    if expected.shape!=(2,3) or not np.allclose(expected,actual,atol=atol,rtol=1e-6):
        raise ValueError(f"Node-transform bounds mismatch: scene={expected.tolist()} baked={actual.tolist()}")
    return actual

def _targets(face_counts,budget,min_faces=4):
    if budget < len(face_counts)*min_faces:
        raise ValueError(f"Face budget {budget} cannot retain {len(face_counts)} mesh parts at {min_faces} faces each")
    total=sum(face_counts)
    if total<=budget: return list(face_counts)
    targets=[max(min_faces,int(budget*n/total)) for n in face_counts]
    while sum(targets)>budget:
        i=max(range(len(targets)),key=lambda j:targets[j]-min_faces)
        if targets[i]<=min_faces: raise ValueError("Cannot distribute face budget")
        targets[i]-=1
    return targets

def build_lod_scene(meshes,budget,decimator:Callable|None=None):
    """Decimate each material-bearing mesh independently and preserve scene separation."""
    if decimator is None:
        def decimator(mesh,target):
            if len(mesh.faces)<=target: return mesh.copy()
            return mesh.simplify_quadric_decimation(face_count=target)
    counts=[len(mesh.faces) for _,mesh in meshes]
    targets=_targets(counts,budget)
    output=trimesh.Scene()
    total=0
    for index,((node,mesh),target) in enumerate(zip(meshes,targets)):
        reduced=decimator(mesh,target)
        if not isinstance(reduced,trimesh.Trimesh):
            raise TypeError(f"Decimator returned non-mesh for node {node}")
        if len(reduced.faces)>target:
            raise ValueError(f"Decimator exceeded per-mesh budget for {node}: {len(reduced.faces)} > {target}")
        geom_name=f"mesh_{index}_{node}"
        output.add_geometry(reduced,geom_name=geom_name,node_name=geom_name)
        total+=len(reduced.faces)
    if total>budget:
        raise ValueError(f"Scene LOD exceeded budget: {total} > {budget}")
    return output,total
