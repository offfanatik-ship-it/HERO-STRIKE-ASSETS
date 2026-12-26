#!/usr/bin/env python3
"""Create local-coordinate GLB previews from named VOX models with palette-index/MATL preservation."""
import json,re,tempfile,zipfile
from collections import Counter
from pathlib import Path
import numpy as np
import trimesh
from midvoxio.voxio import get_vox
from vox_mesh import vox_index_array_to_scene, parse_vox_metadata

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
                palette=vox.palettes[0]
                materials={}
                for material in vox.materials:
                    material_id=material.id[0] if isinstance(material.id,tuple) else material.id
                    materials[int(material_id)]=dict(material.dic)
                named=[]
                for shape in vox.nshps:
                    object_name=shape.node_attr.get("_name",f"nSHP_{shape.node_id}")
                    for model in shape.models:
                        named.append({"name":object_name,"node_id":shape.node_id,"model_id":int(model.id),"attributes":dict(model.attr_dic)})
                model_count=len(vox.voxels)
                full_model_count=len(vox.full_vox)
                vm=parse_vox_metadata(raw)
                custom_palette=vm.get("palette_rgba",[])[:len(palette)]
                palette_matches_custom=(custom_palette==[list(x) for x in palette])
                common={"archive":archive,"source":name,"vox_metadata":vm,"named_models":named,
                        "model_count":model_count,"full_vox_model_count":full_model_count,
                        "material_table_size":len(materials),"palette_matches_custom_parser":palette_matches_custom}
                # Build one specifically named object to verify object selection and local geometry.
                preferred=PREFERRED.get(Path(name).name)
                selected=next((x for x in named if x["name"]==preferred),None)
                if selected is None and named: selected=named[0]
                if selected and 0<=selected["model_id"]<len(vox.full_vox):
                    model_id=selected["model_id"]
                    grid=vox.full_vox[model_id]
                    scene,meta=vox_index_array_to_scene(grid,palette,materials,name+"::"+selected["name"])
                    used=[int(x) for x in np.unique(grid[grid>0])]
                    type_counts=Counter(materials.get(i,{}).get("_type","_diffuse") for i in used)
                    meta["palette_indices_used"]=used
                    meta["material_type_counts"]=dict(type_counts)
                    meta["material_id_range"]=[min(materials),max(materials)] if materials else None
                    meta.update(common)
                    target=out/(Path(name).stem+"_"+safe(selected["name"])+".glb")
                    results.append(export_preview(scene,target,meta,archive,name,raw,selected["name"],model_id,model_count,
                        "raw nSHP model-local grid; nTRN/nGRP transforms intentionally not applied"))
                else:
                    results.append({**common,"status":"no_named_model_available"})
                # Also build MidVoxIO's combined array only as a diagnostic; its implementation applies
                # direct nTRN translations but does not establish full parent/rotation semantics.
                if full_model_count>model_count:
                    grid=vox.full_vox[-1]
                    scene,meta=vox_index_array_to_scene(grid,palette,materials,name+"::midvoxio_combined")
                    used=[int(x) for x in np.unique(grid[grid>0])]
                    type_counts=Counter(materials.get(i,{}).get("_type","_diffuse") for i in used)
                    meta["palette_indices_used"]=used
                    meta["material_type_counts"]=dict(type_counts)
                    meta["material_id_range"]=[min(materials),max(materials)] if materials else None
                    meta.update(common)
                    target=out/(Path(name).stem+"_combined.glb")
                    results.append(export_preview(scene,target,meta,archive,name,raw,"midvoxio_combined",len(vox.full_vox)-1,model_count,
                        "MidVoxIO combined model; direct nTRN translations only; nested groups and rotations unverified"))
    (Path("work/stage-a3")/"vox-mesh-probe.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
