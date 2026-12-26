#!/usr/bin/env python3
"""Extract raw XML scene hierarchy and transform evidence without guessing Teardown semantics.

This is an inventory tool, not a world-transform solver. It deliberately preserves source
pos/rot/scale values and marks all composed transforms as unverified until calibrated
against the exact Teardown build used to author the maps.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from stage_a3_audit import sanitize_xml

TRANSFORM_KEYS = ("pos", "rot", "scale")
GEOMETRY_TAGS = {
    "vox", "voxbox", "instance", "brush", "spawnpoint", "location",
    "rope", "joint", "compound", "environment", "voxscript", "script",
}
CONTAINER_TAGS = {"group", "instance", "compound", "body", "scene"}

def parse_source(path: Path):
    raw = path.read_text(encoding="utf-8-sig")
    clean, renamed = sanitize_xml(raw)
    root = ET.fromstring(clean)
    return root, renamed

def attrs_for(node, renamed):
    return {renamed.get(k, k): v for k, v in node.attrib.items()}

def transform_record(node, renamed):
    attrs = attrs_for(node, renamed)
    return {key: attrs[key] for key in TRANSFORM_KEYS if key in attrs}

def inspect_xml(path: Path, root_dir: Path):
    root, renamed = parse_source(path)
    rows = []
    def walk(node, chain, ancestry):
        tag = str(node.tag)
        attrs = attrs_for(node, renamed)
        local = transform_record(node, renamed)
        current_chain = chain + ([{"tag": tag, "transform": local}] if local else [])
        current_ancestry = ancestry + [{"tag": tag, "name": attrs.get("name"), "transform": local}]
        if tag.lower() in GEOMETRY_TAGS:
            resource = {k: v for k, v in attrs.items()
                        if k.lower() in {"file", "path", "instance", "vox", "model", "script"}}
            rows.append({
                "element": tag,
                "name": attrs.get("name"),
                "source_file": path.relative_to(root_dir).as_posix(),
                "line": None,
                "resource_attributes": resource,
                "local_transform_raw": local,
                "ancestor_chain_raw": current_ancestry,
                "composed_transform": None,
                "world_transform_status": "requires_exact_source_engine_calibration",
            })
        for child in list(node):
            walk(child, current_chain, current_ancestry)
    walk(root, [], [])
    return {
        "source_file": path.relative_to(root_dir).as_posix(),
        "root_element": root.tag,
        "element_count": sum(1 for _ in root.iter()),
        "sanitized_attribute_names": renamed,
        "geometry_and_spawn_nodes": rows,
        "transform_policy": {
            "position_rotation_scale_values": "preserved_as_source_strings",
            "world_transform": "not_computed",
            "reason": "XML transform order, axes, units, pivots, and instance semantics require calibration against the exact Teardown build.",
        },
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", action="append", required=True, help="XML file or directory; repeatable")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    inputs = [Path(x).resolve() for x in args.input]
    files = []
    for item in inputs:
        if item.is_file() and item.suffix.lower() == ".xml":
            files.append(item)
        elif item.is_dir():
            files.extend(sorted(p for p in item.rglob("*.xml") if p.is_file()))
        else:
            raise SystemExit(f"Input is not an XML file or directory: {item}")
    files = sorted(set(files))
    if not files:
        raise SystemExit("No XML files found")
    # Use a common path root so output paths remain stable and relative.
    common = Path(__import__("os").path.commonpath([str(p.parent) for p in files]))
    results = []
    for path in files:
        results.append(inspect_xml(path, common))
    report = {
        "schema_version": 1,
        "source_count": len(results),
        "node_count": sum(len(x["geometry_and_spawn_nodes"]) for x in results),
        "world_transforms_approved": False,
        "sources": results,
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Scene transform inventory: {len(results)} XML files, {report['node_count']} nodes; world transforms NOT approved.")
    print(out)

if __name__ == "__main__":
    main()
