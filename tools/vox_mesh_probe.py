#!/usr/bin/env python3
"""Create local-coordinate GLB previews from named VOX models with palette-index/MATL preservation."""
import json,re,tempfile,zipfile
from collections import Counter
from pathlib import Path
import numpy as np
import trimesh
from midvoxio.voxio import get_vox
from vox_mesh import vox_index_array_to_scene, parse_vox_metadata, parse_vox_scene_graph

SAMPLES={
 "Factory_New_Year.zip":["assets/industrial/beams.vox","assets/industrial/concrete_hangar_wall.vox"],
 "3601800503__TDWF__Widestreet_____Warface_Voxel.zip":["assets/afgan/afgan_walls.vox","brush/afgan/afghan_wood_planks.vox"]
}
PREFERRED={
 "beams.vox":"window-a",
 "concrete_hangar_wall.vox":"wall",
 "afgan_walls.vox":"wall_xlarge_b",
 "afghan_wood_planks.vox":"wood_a"
}
def safe(value):
    return re.sub(r"[^A-Za-z0-9_.-]+","_",value).strip("_")[:48] or "object"

def export_preview(scene,target,meta,archive,name,raw,object_name,model_id,model_count,transform_status):
    scene.export(target)
    loaded=trimesh.load(str(target),force="scene",process=False)
    if not np.allclose(loaded.bounds,scene.bounds,atol=1e-5):
        raise RuntimeError("GLB preview bounds changed: "+name)
    meta.update({"archive":archive,"path":name,"source_bytes":len(raw),"glb_preview":str(target),
        "glb_bytes":target.stat().st_size,"roundtrip_bounds":loaded.bounds.tolist(),
        "object_name":object_name,"model_id":model_id,"model_count":model_count,
        "transform_status":transform_status})
    print("VOX preview complete:",name,object_name,"triangles",meta["triangles"],"materials",meta["palette_materials"],"bytes",meta["glb_bytes"],flush=True)
    return meta

def main():
    source=Path("work/source"); out=Path("work/stage-a3/vox-previews"); out.mkdir(parents=True,exist_ok=True)
    results=[]
    for archive,hints in SAMPLES.items():
        path=source/archive
        with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as td:
            names=z.namelist()
            for hint in hints:
                name=next((x for x in names if x.lower().endswith(hint.lower())),None)
                if not name:
                    results.append({"archive":archive,"requested":hint,"status":"not_found"}); continue
                print("Reading named VOX models:",archive,name,flush=True)
                raw=z.read(name)
                local=Path(td)/"source.vox"; local.write_bytes(raw)
                vox=get_vox(str(local))
                raw_graph=parse_vox_scene_graph(raw)
                if raw_graph["errors"]:
                    raise RuntimeError("Raw VOX scene graph errors: "+repr(raw_graph["errors"][:8]))
                raw_palette=raw_graph["palette_rgba"][:255]
                if not raw_palette:
                    raise RuntimeError("VOX has no RGBA palette chunk")
                palette=np.asarray(raw_palette,dtype=np.uint8)
                materials={int(x["id"]):dict(x["properties"]) for x in raw_graph["materials"]}
                named=[]
                for shape in raw_graph["nodes"]:
                    if shape["kind"]!="nSHP": continue
                    object_name=shape.get("name") or f"nSHP_{shape['id']}"
                    for model in shape["models"]:
                        named.append({"name":object_name,"node_id":shape["id"],
                            "model_id":int(model["model_id"]),"attributes":dict(model["attributes"])})
                model_count=len(raw_graph["models"])
                vm=parse_vox_metadata(raw)
                palette_matches_custom=(raw_palette==vm.get("palette_rgba",[])[:255])
                graph_summary={k:v for k,v in raw_graph.items() if k!="models"}
                graph_summary["models"]=[{k:v for k,v in m.items() if k!="voxels"} for m in raw_graph["models"]]
                common={"archive":archive,"source":name,"vox_metadata":vm,"vox_scene_graph":graph_summary,
                        "named_models":named,"model_count":model_count,
                        "material_table_size":len(materials),"palette_matches_custom_parser":palette_matches_custom}
                preferred=PREFERRED.get(Path(name).name)
                selected=next((x for x in named if x["name"]==preferred),None)
                if selected is None and named: selected=named[0]
                if selected and 0<=selected["model_id"]<model_count:
                    model=raw_graph["models"][selected["model_id"]]
                    dims=model["size"]
                    grid=np.zeros(dims,dtype=np.uint8)
                    records=model["voxels"]
                    if records.size:
                        grid[records[:,0],records[:,1],records[:,2]]=records[:,3]
                    scene,meta=vox_index_array_to_scene(grid,palette,materials,name+"::"+selected["name"])
                    used=[int(x) for x in np.unique(grid[grid>0])]
                    type_counts=Counter(materials.get(i,{}).get("_type","_diffuse") for i in used)
                    meta["palette_indices_used"]=used
                    meta["material_type_counts"]=dict(type_counts)
                    meta["material_id_range"]=[min(materials),max(materials)] if materials else None
                    meta.update(common)
                    target=out/(Path(name).stem+"_"+safe(selected["name"])+".glb")
                    results.append(export_preview(scene,target,meta,archive,name,raw,selected["name"],
                        selected["model_id"],model_count,
                        "raw XYZI model-local grid; scene graph parsed independently; transforms intentionally not applied"))
                else:
                    results.append({**common,"status":"no_named_model_available"})
                # Combined geometry is intentionally omitted: MidVoxIO does not apply the full scene graph.
    (Path("work/stage-a3")/"vox-mesh-probe.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
