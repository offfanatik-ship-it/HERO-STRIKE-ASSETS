#!/usr/bin/env python3
"""Create local-coordinate GLB previews from representative source VOX assets."""
import json,tempfile,zipfile
from pathlib import Path
import numpy as np
import trimesh
from midvoxio.voxio import vox_to_arr
from vox_mesh import vox_array_to_scene, parse_vox_metadata

SAMPLES={
 "Factory_New_Year.zip":["assets/industrial/beams.vox","assets/industrial/concrete_hangar_wall.vox"],
 "3601800503__TDWF__Widestreet_____Warface_Voxel.zip":["assets/afgan/afgan_walls.vox","brush/afgan/afghan_wood_planks.vox"]
}
def main():
    source=Path("work/source"); out=Path("work/stage-a3/vox-previews"); out.mkdir(parents=True,exist_ok=True)
    results=[]
    for archive,hints in SAMPLES.items():
        path=source/archive
        with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as td:
            names=z.namelist()
            for hint in hints:
                name=next((x for x in names if x.lower().endswith(hint.lower())),None)
                if not name: results.append({"archive":archive,"requested":hint,"status":"not_found"}); continue
                print("Meshing VOX:",archive,name,flush=True)
                raw=z.read(name)
                local=Path(td)/"source.vox"; local.write_bytes(raw)
                array=np.asarray(vox_to_arr(str(local),-1))
                scene,meta=vox_array_to_scene(array,name)
                meta["vox_metadata"]=parse_vox_metadata(raw)
                target=out/(Path(name).stem+".glb")
                scene.export(target)
                loaded=trimesh.load(str(target),force="scene",process=False)
                if not np.allclose(loaded.bounds,scene.bounds,atol=1e-5): raise RuntimeError("GLB preview bounds changed: "+name)
                meta.update({"archive":archive,"source_bytes":len(z.read(name)),"glb_preview":str(target),"glb_bytes":target.stat().st_size,"roundtrip_bounds":loaded.bounds.tolist()})
                print("VOX preview complete:",name,"triangles",meta["triangles"],"bytes",meta["glb_bytes"],flush=True)
                results.append(meta)
    (Path("work/stage-a3")/"vox-mesh-probe.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
