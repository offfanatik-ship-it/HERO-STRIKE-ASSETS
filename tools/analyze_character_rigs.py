#!/usr/bin/env python3
"""Build a rigging/retargeting feasibility matrix with rest-pose hierarchy data."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def parse_glb(path: Path):
    raw=path.read_bytes()
    if raw[:4] != b"glTF": raise RuntimeError(f"Not a GLB: {path}")
    off=12; doc=None
    while off+8 <= len(raw):
        size=int.from_bytes(raw[off:off+4],"little")
        kind=int.from_bytes(raw[off+4:off+8],"little")
        off+=8; chunk=raw[off:off+size]; off+=size
        if kind==0x4E4F534A:
            doc=json.loads(chunk.decode("utf-8").rstrip("\x00 \t\r\n")); break
    if doc is None: raise RuntimeError(f"No JSON chunk: {path}")
    nodes=doc.get("nodes",[]); meshes=doc.get("meshes",[]); skins=doc.get("skins",[])
    parents={}
    for parent,node in enumerate(nodes):
        for child in node.get("children",[]):
            parents[child]=parent
    def node_record(i):
        n=nodes[i]
        return {"index":i,"name":n.get("name",f"node_{i}"),
                "parent_index":parents.get(i),
                "translation":n.get("translation",[0,0,0]),
                "rotation":n.get("rotation",[0,0,0,1]),
                "scale":n.get("scale",[1,1,1]),
                "matrix":n.get("matrix")}
    joint_sets=[]
    for skin_index,skin in enumerate(skins):
        joints=[i for i in skin.get("joints",[]) if 0<=i<len(nodes)]
        joint_sets.append({"skin_index":skin_index,"name":skin.get("name",""),
            "joint_count":len(joints),"skeleton_root_index":skin.get("skeleton"),
            "joint_names":[nodes[i].get("name",f"node_{i}") for i in joints],
            "joint_nodes":[node_record(i) for i in joints]})
    mesh_nodes=[]
    for i,node in enumerate(nodes):
        if "mesh" not in node: continue
        mi=node["mesh"]; mesh=meshes[mi] if 0<=mi<len(meshes) else {}
        mesh_nodes.append({"node":node.get("name",f"node_{i}"),"mesh":mesh.get("name",f"mesh_{mi}"),
                           "skin_index":node.get("skin"),"primitives":len(mesh.get("primitives",[]))})
    return {"file":path.name,"bytes":len(raw),"node_count":len(nodes),
            "named_nodes":[n.get("name",f"node_{i}") for i,n in enumerate(nodes) if n.get("name")],
            "mesh_count":len(meshes),"mesh_nodes":mesh_nodes,"material_count":len(doc.get("materials",[])),
            "skins":joint_sets,"animation_names":[a.get("name","unnamed") for a in doc.get("animations",[])],
            "rig_class":"skinned" if skins else "unskinned_mesh",
            "retargeting_next_step":"spatial_bone_mapping_and_pose_test" if skins else "humanoid_rigging_required"}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--characters-dir",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    files=sorted(args.characters_dir.rglob("*.glb"))
    if len(files)!=8: raise SystemExit(f"Expected 8 characters, found {len(files)}")
    rows=[parse_glb(p) for p in files]
    out={"schema":2,"purpose":"Rigging readiness, joint hierarchy and local rest-pose transforms",
         "characters":rows,
         "summary":{"total":len(rows),"skinned":sum(x["rig_class"]=="skinned" for x in rows),
                    "unskinned":sum(x["rig_class"]=="unskinned_mesh" for x in rows),
                    "requires_new_humanoid_rig":[x["file"] for x in rows if x["rig_class"]=="unskinned_mesh"],
                    "requires_retargeting":[x["file"] for x in rows if x["rig_class"]=="skinned"]}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(out["summary"],ensure_ascii=False,indent=2))
    print("CHARACTER_RIG_PROFILE_WITH_REST_POSE_OK")
if __name__=="__main__": main()
