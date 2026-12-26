#!/usr/bin/env python3
"""Build Stage A.3 evidence files from the audited source archives."""
import argparse, json
from collections import Counter
from pathlib import Path

def read(path):
    return json.loads(path.read_text()) if path.exists() else None

def counts(rows):
    unique={}
    for x in rows:
        unique[(x.get("value"),x.get("status"),x.get("resolved"))]=x
    return dict(Counter(x.get("status","unknown") for x in unique.values()))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-dir",default="work/stage-a3")
    a=ap.parse_args()
    out=Path(a.input_dir)
    maps=[]
    for mid in ("factory-new-year","warface-voxel-widestreet"):
        d=read(out/(mid+".json"))
        if not d: raise SystemExit("Missing map audit "+mid)
        reachable=set(d.get("static_xml_reachable",[]))
        root=set(d.get("root_xml_files",[]))
        scene_deps=[x for x in d["dependencies"] if x.get("source") in reachable]
        root_deps=[x for x in d["dependencies"] if x.get("source") in root]
        scripts=set()
        for x in scene_deps+root_deps:
            resolved=x.get("resolved")
            if resolved and resolved.lower().endswith(".lua"): scripts.add(resolved)
        lua_deps=[x for x in d["dependencies"] if x.get("source") in scripts]
        active_calls=[x for x in d["lua_call_sites"] if x.get("source") in scripts]
        active_dynamic=[x for x in d["lua_dynamic_candidates"] if x.get("source") in scripts]
        maps.append({
            "id":mid,"title":d["title"],"archive":d["archive"],
            "inventory":{"files":len(d["inventory"]),"xml_parsed":sum(x.get("xml_parse")=="ok" for x in d["inventory"]),
                         "xml_failed":sum(x.get("xml_parse")=="failed" for x in d["inventory"]),
                         "lua_files":sum(x["path"].lower().endswith(".lua") for x in d["inventory"]),
                         "vox_files":sum(x["format"]=="vox" for x in d["inventory"])},
            "root_xml_files":d.get("root_xml_files",[]),"geometry_scene_entries":d.get("xml_entries",[]),
            "static_xml_reachable":d.get("static_xml_reachable",[]),"static_instance_cycles":d.get("static_instance_cycles",[]),
            "all_unique_dependency_counts":d.get("dependency_counts",{}),
            "geometry_reachable_unique_dependency_counts":counts(scene_deps),
            "root_xml_unique_dependency_counts":counts(root_deps),
            "geometry_reachable_dependencies":scene_deps,"root_xml_dependencies":root_deps,
            "active_lua_scripts":sorted(scripts),"active_lua_dependency_counts":counts(lua_deps),
            "active_lua_dependencies":lua_deps,"active_lua_call_sites":active_calls,
            "active_lua_dynamic_candidates":active_dynamic,
            "all_lua_dynamic_candidates":d.get("lua_dynamic_candidates",[]),
            "spawnpoints":d.get("spawnpoints",[]),"symbolic_object_names":d.get("symbolic_object_names",[]),
            "limitations":d.get("limitations",[])
        })
    zone=read(out/"stage-a3-index.json")
    transform=read(out/"glb-transform-test.json")
    vox=read(out/"vox-probe.json") or []
    vox_mesh=read(out/"vox-mesh-probe.json") or []
    vox_sources={x.get("source"):x for x in vox_mesh if x.get("source")}
    vox_palette_checks={k:v.get("palette_matches_custom_parser") for k,v in vox_sources.items()}
    vox_material_types=Counter(t for x in vox_mesh for t in [m.get("type","unknown") for m in x.get("materials_used",[])])
    vox_named_previews=[x.get("object_name") for x in vox_mesh if x.get("object_name") and x.get("object_name")!="midvoxio_combined"]
    z=next(x for x in zone if x["id"]=="zone9-standoff-2")
    glb=next((x for x in z["files"] if x["format"]=="glb"),None)
    glb_json=(glb or {}).get("glb_audit",{}).get("json") or {}
    rtf=[]
    tde=[]
    for mid in ("factory-new-year","warface-voxel-widestreet"):
        d=read(out/(mid+".json"))
        rtf += [{"map":mid,"path":x["path"],"bytes":x["size"],"signature":x["first16"]} for x in d["inventory"] if x.get("format")=="rtf"]
        tde += [{"map":mid,"path":x["path"],"bytes":x["size"],"first16":x["first16"]} for x in d["inventory"] if x["path"].lower().endswith(".tde")]
    closure={"scope":"Static archive audit; no Lua execution, world-transform calculation, or scene conversion.",
             "maps":maps,"zone9_source":{"archive_bytes":z["archive_bytes"],"archive_sha256":z["archive_sha256"],
             "file_count":len(z["files"]),"glb_file":glb,"transform_test":transform},
             "rtf_files":rtf,"teardown_tde_audio_files":tde,"vox_mesh_previews":vox_mesh}
    (out/"stage-a3-dependency-closure.json").write_text(json.dumps(closure,ensure_ascii=False,indent=2))
    lua={"maps":[{"id":m["id"],"active_scripts":m["active_lua_scripts"],
          "active_call_sites":m["active_lua_call_sites"],"active_dynamic_candidates":m["active_lua_dynamic_candidates"],
          "all_dynamic_candidates":m["all_lua_dynamic_candidates"],"active_lua_dependencies":m["active_lua_dependencies"]} for m in maps]}
    (out/"stage-a3-lua-dynamic-dependencies.json").write_text(json.dumps(lua,ensure_ascii=False,indent=2))
    spawns=[]
    for m in maps:
        for s in m["spawnpoints"]:
            spawns.append({"map":m["id"],"source":s["source"],"parents":s["parents"],"local_position":s.get("pos"),
                "local_rotation":s.get("rot"),"world_transform_status":"requires_source_engine",
                "floor_contact_status":"not_tested","capsule_clearance_status":"not_tested","safe_for_player_spawn":None})
    spawn_doc={"spawnpoints":spawns,"rule":"No spawnpoint is approved until world transform, floor contact, orientation and player-capsule clearance are measured."}
    (out/"stage-a3-spawn-validation.json").write_text(json.dumps(spawn_doc,ensure_ascii=False,indent=2))
    coordinate="""# Stage A.3 — coordinate and transform validation plan

## Required source evidence
- Exact Teardown version/build used to create each map.
- A small exported calibration scene from that same build, plus its XML and VOX files.
- Measured source-engine values for local/world transforms, shape size and bounds.

## Calibration scene
Use an asymmetric model with distinguishable X/Y/Z markers, a non-zero pivot, at least two nested groups, a repeated prefab instance, non-uniform scale, and two non-commuting rotations. Include a one-voxel marker and a floor plane.

## Measurements
For every calibration shape, capture GetShapeLocalTransform, GetShapeWorldTransform, GetShapeSize, and GetShapeBounds (or the equivalent API available in that exact build). Record the active layer and the source XML path. Measure each node both alone and under its parent hierarchy.

## Assertions
1. Confirm which XML axis is vertical and the forward direction from the marker geometry.
2. Confirm default voxel size and per-shape overrides independently.
3. Confirm pivot and origin conventions; do not infer base-center from geometry bounds.
4. Confirm XML rot interpretation and Euler order using single-axis and combined rotations. QuatEuler documentation is a candidate reference, not proof that the XML loader uses the same convention.
5. Confirm parent-child composition, prefab instance transforms, scale inheritance, offset, size, voxbox, and compound semantics.
6. Compare transformed marker positions and world bounds against the original engine with a predeclared numeric tolerance.
7. Only after these pass, convert map geometry and test all spawn candidates against the floor and a player capsule.

## Current decision
Teardown XML/VOX world-transform convention remains requires_source_engine. The separate GLB node-transform regression test validates glTF scene-graph baking only; it does not establish Teardown XML conventions.
"""
    (out/"stage-a3-coordinate-test-plan.md").write_text(coordinate)
    summary=["# HERO STRIKE — Stage A.3 source audit","",
      "This is a read-only audit. No map conversion, final LOD publication, collision approval, manifest generation, or Neon upload was performed.",""]
    for m in maps:
        inv=m["inventory"]
        summary += [f"## {m['title']}",f"- Archive: {m['archive']['name']} ({m['archive']['bytes']} bytes)",f"- Files: {inv['files']}; XML parsed: {inv['xml_parsed']}; XML failures: {inv['xml_failed']}; Lua: {inv['lua_files']}; VOX: {inv['vox_files']}",f"- Geometry XML entry: {', '.join(Path(x).name for x in m['geometry_scene_entries'])}",f"- Static reachable XML: {len(m['static_xml_reachable'])}; instance cycles: {len(m['static_instance_cycles'])}",f"- Unique references in reachable geometry XML: {m['geometry_reachable_unique_dependency_counts']}",f"- Active Lua scripts: {len(m['active_lua_scripts'])}; active dynamic candidates: {len(m['active_lua_dynamic_candidates'])}",f"- Spawn candidates: {len(m['spawnpoints'])} (all local-only; none approved)",""]
    summary += ["## Zone 9 source package",
      f"- Archive bytes: {z['archive_bytes']}; files: {len(z['files'])}; archive SHA-256: {z['archive_sha256']}",
      f"- GLB asset title: {glb_json.get('asset',{}).get('extras',{}).get('title','unknown')}",
      f"- GLB nodes: {glb_json.get('node_count')}; meshes: {glb_json.get('mesh_count')}; textures: {glb_json.get('textures')}; images: {glb_json.get('images')}",
      "- The archive has no XML scene or VOX map geometry; it is not sufficient evidence of a complete playable map.",
      f"- GLB transform test: {'passed' if transform else 'not available'}; result: {transform or {}}",""]
    summary += ["## Special files",
      f"- RTF-with-XML-extension files: {len(rtf)}",
      f"- Teardown .tde audio files: {len(tde)}; official docs describe .tde as encrypted .ogg audio. This audit did not decrypt or play them.",
      f"- Greedy VOX-to-GLB previews: {len(vox_mesh)}; triangle counts: {[x.get('triangles') for x in vox_mesh]}",
      f"- Raw VOX MATL definitions in unique source files: {sum(len(x.get('vox_metadata',{}).get('materials',[])) for x in vox_sources.values())}",
      f"- Named VOX scene nodes in unique source files: {sum(len(x.get('vox_metadata',{}).get('nodes',[])) for x in vox_sources.values())}",
      f"- MidVoxIO palette matches custom RGBA parser: {vox_palette_checks}",
      f"- Selected named-object previews: {vox_named_previews}",
      f"- PBR material types emitted in previews: {dict(vox_material_types)}",""]
    summary += ["## Blocking decisions",
      "- BUILT-IN assets and VoxScripts used by the geometry scenes still require the matching Teardown source-engine data or an explicitly approved replacement.",
      "- XML/VOX axes, units, pivots, rotation order and hierarchy composition remain unverified without a calibration scene measured in the original engine.",
      "- All six spawn candidates remain unverified for world position, floor contact and player-capsule clearance.",
      "- Zone 9 requires a complete map source archive; the current archive is only one GLB asset.",
      "- Do not generate or publish final GLB LODs, collision assets, manifests or APK resources until these blockers are closed.",""]
    (out/"stage-a3-summary.md").write_text("\n".join(summary))
    print("Built Stage A.3 evidence files:",", ".join(p.name for p in out.glob("stage-a3-*")))

if __name__=="__main__": main()
