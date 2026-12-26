#!/usr/bin/env python3
"""Build a source-grounded inventory of VOX resources referenced by reachable XML.

This stage parses VOX structure and records raw geometry metadata only. It does
not mesh, place, scale, rotate, or publish assets as playable map geometry.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from vox_mesh import parse_vox_scene_graph


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _model_summary(model):
    voxels = model["voxels"]
    dims = [int(x) for x in model["size"]]
    occupied = int(model["voxel_count"])
    if occupied:
        coords = voxels[:, :3]
        local_min = [int(coords[:, i].min()) for i in range(3)]
        local_max_exclusive = [int(coords[:, i].max()) + 1 for i in range(3)]
    else:
        local_min = None
        local_max_exclusive = None
    return {
        "model_id": int(model["model_id"]),
        "dimensions_voxels": dims,
        "occupied_voxels": occupied,
        "local_voxel_bounds_min_inclusive": local_min,
        "local_voxel_bounds_max_exclusive": local_max_exclusive,
    }


def inventory_vox_resources(root_dir: Path, dependency_graph: dict):
    root_dir = root_dir.resolve()
    references = []
    unresolved = []
    for source in dependency_graph.get("sources", []):
        source_file = source.get("source_file")
        for ref in source.get("references", []):
            requested = str(ref.get("requested", ""))
            resolved = ref.get("resolved")
            looks_like_vox = Path(requested.replace("\\\\", "/")).suffix.lower() == ".vox"
            if not looks_like_vox:
                continue
            row = {
                "source_xml": source_file,
                "element": ref.get("element"),
                "attribute": ref.get("attribute"),
                "requested": requested,
                "status": ref.get("status"),
                "resolved": resolved,
            }
            if ref.get("status") in ("present", "case_mismatch") and isinstance(resolved, str):
                candidate = (root_dir / resolved).resolve()
                try:
                    candidate.relative_to(root_dir)
                except ValueError:
                    row["status"] = "unsafe_resolved_path"
                    unresolved.append(row)
                    continue
                if candidate.is_file() and candidate.suffix.lower() == ".vox":
                    references.append((candidate, row))
                else:
                    row["status"] = "resolved_file_missing_or_not_vox"
                    unresolved.append(row)
            else:
                unresolved.append(row)

    unique = {}
    for path, ref in references:
        rel = path.relative_to(root_dir).as_posix()
        unique.setdefault(rel, {"path": path, "references": []})["references"].append(ref)

    assets = []
    for rel in sorted(unique):
        path = unique[rel]["path"]
        base = {
            "source_file": rel,
            "source_bytes": path.stat().st_size,
            "source_sha256": sha256_file(path),
            "xml_reference_count": len(unique[rel]["references"]),
            "xml_references": unique[rel]["references"],
        }
        try:
            parsed = parse_vox_scene_graph(path.read_bytes())
            models = [_model_summary(model) for model in parsed["models"]]
            model_nodes = parsed.get("model_nodes", [])
            base.update({
                "parse_status": "parsed" if not parsed["errors"] else "parsed_with_errors",
                "vox_version": parsed.get("version"),
                "models": models,
                "model_count": len(models),
                "scene_graph": parsed.get("scene_graph"),
                "scene_node_count": len(parsed.get("nodes", [])),
                "model_reference_count": len(model_nodes),
                "model_references": model_nodes,
                "layers": parsed.get("layers", []),
                "materials": parsed.get("materials", []),
                "palette_entry_count": len(parsed.get("palette_rgba", [])),
                "warnings": parsed.get("warnings", []),
                "errors": parsed.get("errors", []),
                "transform_policy": "raw VOX axes/voxel units only; no XML placement, pivot, Teardown axis conversion, or world transform applied",
                "world_transform_approved": False,
            })
        except Exception as exc:
            base.update({
                "parse_status": "rejected",
                "error_type": type(exc).__name__,
                "error": str(exc)[:1000],
                "world_transform_approved": False,
            })
        assets.append(base)

    return {
        "schema_version": 1,
        "entrypoint": dependency_graph.get("entrypoint"),
        "reachable_xml_count": dependency_graph.get("reachable_xml_count"),
        "xml_vox_reference_count": len(references) + len(unresolved),
        "unique_vox_resource_count": len(assets),
        "parsed_vox_resource_count": sum(a.get("parse_status") == "parsed" for a in assets),
        "rejected_or_error_vox_resource_count": sum(a.get("parse_status") != "parsed" for a in assets),
        "unresolved_vox_reference_count": len(unresolved),
        "unresolved_references": unresolved,
        "assets": assets,
        "policy": {
            "only_reachable_xml_literal_references": True,
            "lua_dynamic_paths_evaluated": False,
            "builtins_resolved": False,
            "geometry_meshed": False,
            "world_transforms_approved": False,
            "playable_map": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--dependency-graph", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    graph = json.loads(args.dependency_graph.read_text(encoding="utf-8"))
    report = inventory_vox_resources(args.root, graph)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"VOX inventory: {report['unique_vox_resource_count']} unique resources, "
          f"{report['parsed_vox_resource_count']} parsed, "
          f"{report['unresolved_vox_reference_count']} unresolved references")


if __name__ == "__main__":
    main()
