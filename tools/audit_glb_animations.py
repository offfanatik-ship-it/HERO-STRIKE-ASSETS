#!/usr/bin/env python3
"""Audit embedded skeletal animation clips in HERO STRIKE GLB sources and CC0 motion pack. (Roster manifest input.)"""
from __future__ import annotations
import argparse, json, zipfile
from pathlib import Path

def read_glb(path: Path):
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise RuntimeError(f"Invalid GLB: {path}")
    offset = 12
    doc = None
    while offset + 8 <= len(data):
        size = int.from_bytes(data[offset:offset+4], "little")
        kind = int.from_bytes(data[offset+4:offset+8], "little")
        offset += 8
        chunk = data[offset:offset+size]
        offset += size
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8").rstrip("\x00 \t\r\n"))
            break
    if doc is None:
        raise RuntimeError(f"GLB JSON chunk missing: {path}")
    nodes = doc.get("nodes", [])
    skins = doc.get("skins", [])
    animations = []
    for anim in doc.get("animations", []):
        target_nodes = sorted({nodes[ch.get("target", {}).get("node", -1)].get("name", f"node_{ch.get('target', {}).get('node', -1)}")
                               for ch in anim.get("channels", [])
                               if 0 <= ch.get("target", {}).get("node", -1) < len(nodes)})
        animations.append({"name": anim.get("name", "unnamed"), "channels": len(anim.get("channels", [])),
                           "target_nodes": target_nodes[:24]})
    return {"file": path.name, "bytes": len(data), "meshes": len(doc.get("meshes", [])),
            "skins": [{"name": s.get("name", ""), "joints": len(s.get("joints", []))} for s in skins],
            "animations": animations, "animation_count": len(animations)}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--characters-dir", type=Path, required=True)
    p.add_argument("--animation-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    chars = [read_glb(x) for x in sorted(a.characters_dir.rglob("*.glb"))]
    motions = [read_glb(x) for x in sorted(a.animation_dir.rglob("*.glb"))]
    report = {"schema": 1, "character_models": chars, "cc0_motion_assets": motions,
              "totals": {"characters": len(chars), "characters_with_clips": sum(bool(x["animation_count"]) for x in chars),
                         "character_clips": sum(x["animation_count"] for x in chars),
                         "motion_files": len(motions), "motion_clips": sum(x["animation_count"] for x in motions)}}
    if len(chars) != 8:
        found = [x["file"] for x in chars]
        raise SystemExit(f"Expected 8 character GLBs recursively, found {len(chars)}: {found}")
    stems = [Path(x["file"]).stem.lower() for x in chars]
    if len(set(stems)) != 8:
        raise SystemExit(f"Duplicate character GLB basenames: {stems}")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("CHARACTER_ANIMATION_AUDIT_OK")

if __name__ == "__main__":
    main()
