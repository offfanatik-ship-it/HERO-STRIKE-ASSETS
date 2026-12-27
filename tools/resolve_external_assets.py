#!/usr/bin/env python3
"""Resolve missing Teardown built-ins with explicitly licensed CC0 GLB substitutes."""
import hashlib, io, json, os, sys, urllib.request, zipfile
from pathlib import Path

import trimesh

ASSETS = {
    "bedroom_chair": ("https://cdn.3dassets.dev/assets/26726/v1/model.glb", "CC0 1.0", "Dining chair, Haunted House and Ghost Hunting Kit"),
    "bedroom_table": ("https://cdn.3dassets.dev/assets/26719/v1/model.glb", "CC0 1.0", "Bedside cabinet, Haunted House and Ghost Hunting Kit"),
    "livingroom_sofa": ("https://cdn.3dassets.dev/assets/38777/v1/model.glb", "CC0 1.0", "Sofa Two Seat, Bedroom and Living Room Furniture"),
    "livingroom_table": ("https://cdn.3dassets.dev/assets/17140/v1/model.glb", "CC0 1.0", "Coffee Table, Cozy Home Interiors"),
    "parking_lamp": ("https://cdn.3dassets.dev/assets/27277/v1/model.glb", "CC0 1.0", "Sodium Street Light, Halloween Slasher Street"),
}
def main():
    root=Path(sys.argv[1]); mp=root/"map.json"; manifest_path=root/"manifest.json"; report_path=root/"map-build-report.json"
    data=json.loads(mp.read_text(encoding="utf-8"))
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    report=json.loads(report_path.read_text(encoding="utf-8"))
    mesh_dir=root/"meshes"; mesh_dir.mkdir(exist_ok=True)
    for key,(url,license_name,title) in ASSETS.items():
        dest=mesh_dir/f"cc0_{key}.glb"
        req=urllib.request.Request(url,headers={"User-Agent":"HERO-STRIKE-build/1.0"})
        with urllib.request.urlopen(req,timeout=60) as response:
            raw=response.read()
        if len(raw)<20 or raw[:4]!=b"glTF":
            raise RuntimeError(f"Invalid GLB download for {key}")
        total=int.from_bytes(raw[8:12],"little")
        if total!=len(raw): raise RuntimeError(f"GLB length mismatch for {key}: {total}!={len(raw)}")

        # Normalize third-party GLB geometry through trimesh. Some CC0 sources
        # require KHR_mesh_quantization, which the project's Godot importer
        # cannot load. Re-exporting decodes quantized vertex attributes into
        # ordinary float buffers and emits a broadly compatible GLB.
        scene=trimesh.load(io.BytesIO(raw),file_type="glb",force="scene",process=False)
        if not isinstance(scene,trimesh.Scene) or not scene.geometry:
            raise RuntimeError(f"CC0 GLB contains no importable scene geometry: {key}")
        normalized=scene.export(file_type="glb")
        if not isinstance(normalized,bytes) or len(normalized)<20 or normalized[:4]!=b"glTF":
            raise RuntimeError(f"Failed to normalize CC0 GLB: {key}")
        if int.from_bytes(normalized[8:12],"little")!=len(normalized):
            raise RuntimeError(f"Normalized GLB length mismatch: {key}")
        # Confirm the incompatible extension is no longer declared.
        json_len=int.from_bytes(normalized[12:16],"little")
        gltf=json.loads(normalized[20:20+json_len].decode("utf-8").rstrip(" \\t\\r\\n\\0"))
        extensions=set(gltf.get("extensionsRequired",[]))
        if "KHR_mesh_quantization" in extensions:
            raise RuntimeError(f"GLB normalization retained unsupported KHR_mesh_quantization: {key}")
        raw=normalized
        dest.write_bytes(raw)
        data["mesh_files"][f"cc0_{key}"]=f"meshes/{dest.name}"
        print(f"CC0_ASSET={key} bytes={len(raw)} sha256={hashlib.sha256(raw).hexdigest()} url={url}")
    placements=[]
    resolved=[]
    for index,dep in enumerate(data.get("external_dependency_records",[])):
        ref=str(dep.get("ref","")).lower()
        obj=str(dep.get("attributes",{}).get("object","")).lower()
        if "bedroom_oldie_set" in ref:
            key="bedroom_chair" if obj=="chair" else "bedroom_table"
        elif "livingroom_oldie_set" in ref:
            key="livingroom_sofa" if obj=="couch with blanket" else "livingroom_table"
        elif "floor_lamp_parking_lot_single" in ref:
            key="parking_lamp"
        else:
            raise RuntimeError(f"No CC0 replacement mapping for {dep.get('ref')} / {obj}")
        tr=dep.get("source_world_transform",{})
        pos=tr.get("pos",[]); rot=tr.get("rot_quaternion_xyzw",[])
        if len(pos)!=3 or len(rot)!=4: raise RuntimeError(f"Bad transform for dependency {index}")
        mesh_id=f"cc0_{key}"
        placements.append({
            "name":f"External_CC0_{index:04d}_{key}",
            "mesh_id":mesh_id,
            "position":pos,
            "rotation_xyzw":rot,
            "scale":1.0,
            "external_ref":dep.get("ref",""),
            "source_object":obj,
            "replacement_asset":ASSETS[key][2],
            "license":"CC0 1.0"
        })
        dep["replacement_mesh_id"]=mesh_id
        dep["replacement_asset"]=ASSETS[key][2]
        dep["replacement_license"]="CC0 1.0"
        resolved.append({"source_ref":dep.get("ref"),"source_object":obj,"mesh_id":mesh_id,"asset":ASSETS[key][2],"license":"CC0 1.0"})
    spawnpoints=[x for x in data.get("source_placements",[]) if x.get("kind")=="spawnpoint"]
    eligible=[]
    for item in spawnpoints:
        attrs=item.get("attributes",{})
        tags=(str(attrs.get("tags",""))+" "+str(attrs.get("name",""))).lower()
        if "nocull" not in tags:
            eligible.append(item)
    if not eligible:
        raise RuntimeError("No non-nocull PlayerSpawn source exists; refusing to invent spawn coordinates")
    selected_spawn=eligible[0]
    spawn_transform=selected_spawn.get("source_world_transform",{})
    if len(spawn_transform.get("pos",[]))!=3 or len(spawn_transform.get("rot_quaternion_xyzw",[]))!=4:
        raise RuntimeError("Selected PlayerSpawn has an invalid world transform")
    data["player_spawn"]={"position":spawn_transform["pos"],"rotation_xyzw":spawn_transform["rot_quaternion_xyzw"],"source":selected_spawn.get("source",""),"attributes":selected_spawn.get("attributes",{}),"selection_rule":"first source spawnpoint not tagged nocull","candidate_count":len(spawnpoints)}
    data["external_model_placements"]=placements
    data["missing_external_dependencies_source"]=data.get("missing_external_dependencies",[])
    data["missing_external_dependencies"]=[]
    data["resolved_external_dependencies"]=resolved
    manifest["mesh_count"]=len(data["mesh_files"])
    manifest["external_dependency_count"]=len(data.get("external_dependency_records",[]))
    manifest["resolved_external_dependency_count"]=len(placements)
    manifest["missing_external_dependencies"]=[]
    manifest["external_model_placement_count"]=len(placements)
    report["resolved_external_dependency_count"]=len(placements)
    report["resolved_external_assets"]=resolved
    report["external_dependencies"]=[]
    mp.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (root/"THIRD_PARTY_ASSETS.txt").write_text(
        "CC0 1.0 Universal substitute assets included for missing Teardown built-ins.\n"+
        "\n".join(f"{key}: {title} | {url} | {lic}" for key,(url,lic,title) in ASSETS.items())+
        "\nThese are functional substitutes, not exact copies of the original Teardown assets.\n",encoding="utf-8")
    zip_path=root.parent/"widestreet-godot-stage2.zip"
    with zipfile.ZipFile(zip_path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(root.rglob("*")):
            if f.is_file(): z.write(f,f.relative_to(root).as_posix())
    print(f"EXTERNAL_CC0_REPLACEMENTS={len(placements)}")
    print(f"EXTERNAL_CC0_UNIQUE_ASSETS={len(ASSETS)}")
    print(f"EXTERNAL_MISSING_DEPENDENCIES={len(data['missing_external_dependencies'])}")
    print(f"EXTERNAL_CC0_PACKAGE_BYTES={zip_path.stat().st_size}")
if __name__=="__main__": main()
