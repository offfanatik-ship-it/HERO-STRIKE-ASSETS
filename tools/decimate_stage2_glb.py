#!/usr/bin/env python3
"""Color-aware mobile mesh reduction for generated Widestreet GLB files."""
from __future__ import annotations
import argparse, json, zipfile
from pathlib import Path
import numpy as np
import trimesh
import fast_simplification


def reduce_mesh(path: Path, reduction: float) -> dict:
    mesh = trimesh.load(str(path), force="mesh", process=False)
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0:
        raise RuntimeError(f"Empty or unsupported GLB mesh: {path}")
    colors = np.asarray(mesh.visual.vertex_colors, dtype=np.uint8)
    if colors.shape != (len(mesh.vertices), 4):
        raise RuntimeError(f"Missing RGBA vertex colors: {path}")
    face_colors = colors[mesh.faces[:, 0]]
    if not np.all(colors[mesh.faces] == face_colors[:, None, :]):
        raise RuntimeError(f"Non-uniform face colors cannot be safely reduced: {path}")
    unique_colors, group_ids = np.unique(face_colors, axis=0, return_inverse=True)
    vertices_out, faces_out, colors_out = [], [], []
    vertex_offset = 0
    before = len(mesh.faces)
    for group_index, color in enumerate(unique_colors):
        group_faces = mesh.faces[group_ids == group_index]
        used_vertices, inverse = np.unique(group_faces.reshape(-1), return_inverse=True)
        local_vertices = np.asarray(mesh.vertices[used_vertices], dtype=np.float64)
        local_faces = inverse.reshape((-1, 3)).astype(np.int64)
        local = trimesh.Trimesh(vertices=local_vertices, faces=local_faces, process=True)
        if len(local.faces):
            local.update_faces(local.unique_faces())
            local.remove_unreferenced_vertices()
        if len(local.faces) > 256:
            points, triangles = fast_simplification.simplify(
                np.asarray(local.vertices, dtype=np.float64),
                np.asarray(local.faces, dtype=np.int32),
                target_reduction=reduction,
                preserve_border=True,
            )
            if len(triangles) == 0:
                raise RuntimeError(f"Decimator returned an empty mesh: {path} color={color.tolist()}")
            local_vertices = np.asarray(points, dtype=np.float64)
            local_faces = np.asarray(triangles, dtype=np.int64)
        else:
            local_vertices = np.asarray(local.vertices, dtype=np.float64)
            local_faces = np.asarray(local.faces, dtype=np.int64)
        if len(local_faces) == 0:
            continue
        vertices_out.append(local_vertices)
        faces_out.append(local_faces + vertex_offset)
        colors_out.append(np.tile(color, (len(local_vertices), 1)))
        vertex_offset += len(local_vertices)
    if not faces_out:
        raise RuntimeError(f"Color-aware reduction removed all faces: {path}")
    result = trimesh.Trimesh(
        vertices=np.vstack(vertices_out),
        faces=np.vstack(faces_out),
        visual=trimesh.visual.ColorVisuals(vertex_colors=np.vstack(colors_out).astype(np.uint8)),
        process=False,
    )
    temp = path.with_suffix(".reduced.glb")
    result.export(str(temp))
    temp.replace(path)
    return {"file": str(path.name), "triangles_before": before, "triangles_after": len(result.faces),
            "reduction": round(1.0 - len(result.faces) / before, 5), "bytes": path.stat().st_size,
            "color_groups": len(unique_colors)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("map_directory")
    parser.add_argument("--target-reduction", type=float, default=0.8)
    args = parser.parse_args()
    if not 0.0 < args.target_reduction < 0.95:
        raise SystemExit("target reduction must be between 0 and 0.95")
    root = Path(args.map_directory)
    report_path = root / "map-build-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    results = []
    for mesh in sorted((root / "meshes").glob("*.glb")):
        results.append(reduce_mesh(mesh, args.target_reduction))
    total_before = sum(x["triangles_before"] for x in results)
    total_after = sum(x["triangles_after"] for x in results)
    total_bytes = sum(x["bytes"] for x in results)
    report["triangles_before_mobile_reduction"] = total_before
    report["triangles"] = total_after
    report["mesh_bytes"] = total_bytes
    report["vertices"] = sum(len(trimesh.load(str(root / "meshes" / x["file"]), force="mesh", process=False).vertices) for x in results)
    report["mobile_reduction"] = {"target_reduction": args.target_reduction,
                                  "actual_reduction": round(1.0-total_after/max(1,total_before),5),
                                  "mesh_count": len(results), "meshes": results}
    for item in report.get("variants", []):
        match = next((x for x in results if x["file"] == Path(item["file"]).name), None)
        if match:
            item["triangles_before_mobile_reduction"] = item["triangles"]
            item["triangles"] = match["triangles_after"]
            item["bytes"] = match["bytes"]
    if report.get("voxbox_mesh"):
        match = next((x for x in results if x["file"] == Path(report["voxbox_mesh"]["file"]).name), None)
        if match:
            report["voxbox_mesh"]["triangles_before_mobile_reduction"] = report["voxbox_mesh"]["triangles"]
            report["voxbox_mesh"]["triangles"] = match["triangles_after"]
            report["voxbox_mesh"]["bytes"] = match["bytes"]
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"mesh_count": len(results), "triangles_before": total_before,
                      "triangles_after": total_after, "actual_reduction": report["mobile_reduction"]["actual_reduction"],
                      "mesh_bytes": total_bytes}, ensure_ascii=False))
    zip_path = root.parent / "widestreet-godot-stage2.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(root.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(root).as_posix())
    print("OPTIMIZED_PACKAGE_BYTES=", zip_path.stat().st_size)


if __name__ == "__main__":
    main()
