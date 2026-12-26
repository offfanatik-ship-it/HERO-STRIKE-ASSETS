#!/usr/bin/env python3
"""Probe representative Teardown VOX assets through the project's MidVoxIO decoder."""
import argparse, json, tempfile, zipfile
from pathlib import Path
import numpy as np
from midvoxio.voxio import vox_to_arr

SAMPLES={
 "factory-new-year.zip":[
  "assets/industrial/beams.vox",
  "assets/wf textures/cargo_container_side_diff.vox",
  "assets/industrial/concrete_hangar_wall.vox"],
 "3601800503__TDWF__Widestreet_____Warface_Voxel.zip":[
  "brush/afgan/afghan_wood_planks.vox",
  "assets/afgan/afgan_walls.vox",
  "assets/wf textures/metal_sheet_fence_diff.vox"]
}

def probe(archive: Path,hints):
    rows=[]
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as td:
        names=[n for n in z.namelist() if n.lower().endswith(".vox")]
        selected=[]
        for hint in hints:
            match=next((n for n in names if n.lower().endswith(hint.lower())),None)
            if match: selected.append(match)
        if not selected:
            selected=names[:3]
        for index,name in enumerate(selected):
            target=Path(td)/f"sample_{index}.vox"
            target.write_bytes(z.read(name))
            try:
                arr=np.asarray(vox_to_arr(str(target),-1))
                row={"archive":archive.name,"path":name,"array_shape":list(arr.shape),"dtype":str(arr.dtype),"ndim":int(arr.ndim)}
                if arr.ndim==4 and arr.shape[-1]>=4:
                    occupied=arr[...,3]>0
                    row["occupied_voxels"]=int(occupied.sum())
                    row["alpha_values"]=np.unique(arr[...,3]).tolist()[:32]
                    row["unique_rgb_on_occupied"]=int(np.unique(arr[occupied][...,:3],axis=0).shape[0]) if occupied.any() else 0
                    row["rgb_sample"]=np.unique(arr[occupied][...,:3],axis=0)[:8].tolist() if occupied.any() else []
                rows.append(row)
            except Exception as exc:
                rows.append({"archive":archive.name,"path":name,"decode_error":type(exc).__name__+": "+str(exc)})
    return rows

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--source-dir",default="work/source")
    args=ap.parse_args()
    root=Path(args.source_dir)
    result=[]
    for archive,hints in SAMPLES.items():
        path=root/archive
        if not path.exists(): raise SystemExit("Missing archive "+str(path))
        result.extend(probe(path,hints))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    Path("work/stage-a3/vox-probe.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
