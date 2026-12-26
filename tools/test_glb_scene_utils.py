#!/usr/bin/env python3
"""Verify GLB node transforms using the actual Zone 9 source archive or a synthetic scene."""
import argparse, json, tempfile, zipfile
from pathlib import Path
import numpy as np
import trimesh
from glb_scene_utils import transformed_meshes, assert_scene_bounds, build_lod_scene

def check(scene,label):
    meshes=transformed_meshes(scene)
    baked=assert_scene_bounds(scene,meshes,atol=2e-4)
    raw_geometries=[g for g in scene.geometry.values() if isinstance(g,trimesh.Trimesh)]
    raw_bounds=np.vstack((np.min([g.bounds[0] for g in raw_geometries],axis=0),np.max([g.bounds[1] for g in raw_geometries],axis=0)))
    transformed=build_lod_scene(meshes,150000)
    if not np.allclose(transformed[0].bounds,baked,atol=2e-4):
        raise AssertionError("Baked scene bounds changed while rebuilding GLB scene")
    lod_counts={}
    source_textured=sum(getattr(mesh.visual,"kind",None)=="texture" for _,mesh in meshes)
    source_materials=sum(getattr(mesh.visual,"material",None) is not None for _,mesh in meshes)
    for budget in (150000,75000,35000,12000):
        lod_scene,triangles=build_lod_scene(meshes,budget)
        if triangles>budget: raise AssertionError(f"LOD budget exceeded: {triangles}>{budget}")
        lod_textured=sum(getattr(mesh.visual,"kind",None)=="texture" for mesh in lod_scene.geometry.values())
        lod_materials=sum(getattr(mesh.visual,"material",None) is not None for mesh in lod_scene.geometry.values())
        print("  budget",budget,"triangles",triangles,"visual kinds",[getattr(mesh.visual,"kind",None) for mesh in lod_scene.geometry.values()],"materials",lod_materials)
        if source_materials and lod_materials!=source_materials:
            raise AssertionError(f"LOD materials lost: {lod_materials} != {source_materials}")
        lod_counts[str(budget)]={"triangles":triangles,"textured_meshes":lod_textured,"material_meshes":lod_materials}
    with tempfile.TemporaryDirectory() as td:
        target=Path(td)/"roundtrip.glb"
        transformed[0].export(target)
        loaded=trimesh.load(str(target),force="scene",process=False)
        if not np.allclose(loaded.bounds,baked,atol=2e-3):
            raise AssertionError(f"GLB round-trip bounds mismatch: {loaded.bounds} != {baked}")
    print(f"{label}: PASS")
    print("  geometry nodes:",len(meshes))
    print("  raw geometry bounds (node transforms omitted):",raw_bounds.tolist())
    print("  scene/world bounds:",baked.tolist())
    print("  world-space triangle count:",sum(len(m.faces) for _,m in meshes))
    print("  source textured meshes:",source_textured)
    print("  source material meshes:",source_materials)
    if "lod_counts" in locals(): print("  LOD face budgets:",lod_counts)
    if not label.startswith("synthetic"):
        out=Path("work/stage-a3")
        out.mkdir(parents=True,exist_ok=True)
        report={"source":label,"geometry_nodes":len(meshes),"raw_geometry_bounds_without_node_transforms":raw_bounds.tolist(),
                "world_bounds_with_node_transforms":baked.tolist(),"world_space_triangles":sum(len(m.faces) for _,m in meshes),
                "source_textured_meshes":source_textured,"lod_budgets":lod_counts}
        (out/"glb-transform-test.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))

def synthetic():
    scene=trimesh.Scene()
    box=trimesh.creation.box(extents=[2,1,3])
    a=trimesh.transformations.translation_matrix([10,2,-4])
    b=trimesh.transformations.rotation_matrix(np.deg2rad(37),[0,1,0])
    b[:3,3]=[-7,1,9]
    scene.add_geometry(box,geom_name="box_a",node_name="node_a",transform=a)
    scene.add_geometry(box,geom_name="box_b",node_name="node_b",transform=b)
    check(scene,"synthetic parented transforms")

def from_archive(path):
    with zipfile.ZipFile(path) as z:
        matches=[n for n in z.namelist() if n.lower().endswith(".glb")]
        if not matches: raise RuntimeError("No GLB in source archive")
        name=next((n for n in matches if "zone9_real_light.glb" in n.lower()),matches[0])
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"source.glb"
            p.write_bytes(z.read(name))
            scene=trimesh.load(str(p),force="scene",process=False)
            check(scene,name)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--archive")
    args=ap.parse_args()
    synthetic()
    if args.archive: from_archive(args.archive)
