#!/usr/bin/env python3
"""Color-aware mobile mesh reduction for generated Widestreet GLB files."""
from __future__ import annotations
import argparse, json, shutil, struct, zipfile
from pathlib import Path
import numpy as np
import trimesh
import fast_simplification


def read_glb(path: Path):
    data = path.read_bytes()
    if len(data) < 20:
        raise RuntimeError(f"Truncated GLB: {path}")
    magic, version, total = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67 or version != 2 or total != len(data):
        raise RuntimeError(f"Invalid GLB header: {path}")
    json_len, json_type = struct.unpack_from("<II", data, 12)
    if json_type != 0x4E4F534A or json_len % 4 or 20 + json_len + 8 > len(data):
        raise RuntimeError(f"Invalid GLB JSON chunk header: {path}")
    doc = json.loads(data[20:20+json_len].decode("utf-8").rstrip(" \\0"))
    bin_header = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<II", data, bin_header)
    if bin_type != 0x004E4942 or bin_header + 8 + bin_len != len(data):
        raise RuntimeError(f"Invalid GLB BIN chunk header or length: {path}")
    binary = memoryview(data)[bin_header+8:bin_header+8+bin_len]
    primitive = doc["meshes"][0]["primitives"][0]
    accessors = doc["accessors"]
    views = doc["bufferViews"]
    if not all(k in primitive["attributes"] for k in ("POSITION", "NORMAL", "COLOR_0")):
        raise RuntimeError(f"GLB lacks required vertex attributes: {path}")
    def accessor(index, dtype, width):
        a = accessors[index]
        v = views[a["bufferView"]]
        start = int(v.get("byteOffset", 0)) + int(a.get("byteOffset", 0))
        count = int(a["count"])
        return np.frombuffer(binary[start:start+count*width*np.dtype(dtype).itemsize], dtype=dtype).reshape((count, width)).copy()
    position_accessor = accessors[primitive["attributes"]["POSITION"]]
    normal_accessor = accessors[primitive["attributes"]["NORMAL"]]
    color_accessor = accessors[primitive["attributes"]["COLOR_0"]]
    if any(a.get("componentType") != 5126 for a in (position_accessor, normal_accessor, color_accessor)):
        raise RuntimeError(f"GLB vertex attributes are not FLOAT: {path}")
    pos = accessor(primitive["attributes"]["POSITION"], np.float32, 3)
    normals = accessor(primitive["attributes"]["NORMAL"], np.float32, 3)
    colors = accessor(primitive["attributes"]["COLOR_0"], np.float32, 4)
    if len(normals) != len(pos) or len(colors) != len(pos):
        raise RuntimeError(f"GLB vertex attribute counts differ: {path}")
    ia = accessors[primitive["indices"]]
    if ia.get("componentType") != 5125 or ia.get("type") != "SCALAR" or int(ia["count"]) % 3:
        raise RuntimeError(f"GLB indices are not uint32 triangles: {path}")
    iv = views[ia["bufferView"]]
    istart = int(iv.get("byteOffset", 0)) + int(ia.get("byteOffset", 0))
    indices = np.frombuffer(binary[istart:istart+int(ia["count"])*4], dtype=np.uint32).copy()
    faces = indices.reshape((-1, 3))
    if len(faces) and int(faces.max()) >= len(pos):
        raise RuntimeError(f"GLB index references a missing vertex: {path}")
    if not np.isfinite(pos).all() or not np.isfinite(colors).all():
        raise RuntimeError(f"GLB contains non-finite vertex data: {path}")
    return pos, normals, colors, faces


def write_glb(path: Path, vertices, normals, colors, faces):
    vertices = np.asarray(vertices, dtype=np.float32)
    normals = np.asarray(normals, dtype=np.float32)
    colors = np.asarray(colors, dtype=np.float32)
    indices = np.asarray(faces, dtype=np.uint32).reshape(-1)
    arrays = [vertices.tobytes(), normals.tobytes(), colors.tobytes(), indices.tobytes()]
    offsets, cursor = [], 0
    for payload in arrays:
        offsets.append(cursor)
        cursor += len(payload)
    binary = b"".join(arrays)
    doc = {
        "asset": {"version": "2.0", "generator": "HERO STRIKE Widestreet color-aware mobile decimator"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": path.stem, "mesh": 0}],
        "meshes": [{"name": path.stem, "primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2},
            "indices": 3, "material": 0, "mode": 4
        }]}],
        "materials": [{"name": "VOX vertex colors", "pbrMetallicRoughness": {
            "baseColorFactor": [1,1,1,1], "metallicFactor": 0, "roughnessFactor": 1
        }}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer":0,"byteOffset":offsets[0],"byteLength":len(arrays[0]),"target":34962},
            {"buffer":0,"byteOffset":offsets[1],"byteLength":len(arrays[1]),"target":34962},
            {"buffer":0,"byteOffset":offsets[2],"byteLength":len(arrays[2]),"target":34962},
            {"buffer":0,"byteOffset":offsets[3],"byteLength":len(arrays[3]),"target":34963}
        ],
        "accessors": [
            {"bufferView":0,"componentType":5126,"count":len(vertices),"type":"VEC3",
             "min":vertices.min(axis=0).tolist(),"max":vertices.max(axis=0).tolist()},
            {"bufferView":1,"componentType":5126,"count":len(normals),"type":"VEC3"},
            {"bufferView":2,"componentType":5126,"count":len(colors),"type":"VEC4"},
            {"bufferView":3,"componentType":5125,"count":len(indices),"type":"SCALAR"}
        ]
    }
    js = json.dumps(doc, separators=(",",":")).encode("utf-8")
    js += b" " * ((4-len(js)%4)%4)
    binary += b"\0" * ((4-len(binary)%4)%4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    with path.open("wb") as out:
        out.write(struct.pack("<III",0x46546C67,2,total))
        out.write(struct.pack("<II",len(js),0x4E4F534A)); out.write(js)
        out.write(struct.pack("<II",len(binary),0x004E4942)); out.write(binary)


def compute_vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    triangles = vertices[faces]
    face_normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    count = len(vertices)
    normals = np.zeros((count, 3), dtype=np.float64)
    for axis in range(3):
        weighted = face_normals[:, axis]
        normals[:, axis] = (
            np.bincount(faces[:, 0], weights=weighted, minlength=count)
            + np.bincount(faces[:, 1], weights=weighted, minlength=count)
            + np.bincount(faces[:, 2], weights=weighted, minlength=count)
        )
    lengths = np.linalg.norm(normals, axis=1)
    valid = lengths > 1e-12
    normals[valid] /= lengths[valid, None]
    normals[~valid] = (0.0, 1.0, 0.0)
    return normals.astype(np.float32)


def reduce_mesh(path: Path, reduction: float, preserve_border: bool = True) -> dict:
    positions, _normals, rgba, faces = read_glb(path)
    if len(faces) == 0:
        raise RuntimeError(f"Empty GLB mesh: {path}")
    colors = np.clip(np.rint(rgba * 255.0), 0, 255).astype(np.uint8)
    face_colors = colors[faces[:, 0]]
    if not np.all(colors[faces] == face_colors[:, None, :]):
        raise RuntimeError(f"Non-uniform face colors cannot be safely reduced: {path}")
    unique_colors, group_ids = np.unique(face_colors, axis=0, return_inverse=True)
    vertices_out, faces_out, colors_out, normals_out = [], [], [], []
    vertex_offset = 0
    before = len(faces)
    for group_index, color in enumerate(unique_colors):
        group_faces = faces[group_ids == group_index]
        used_vertices, inverse = np.unique(group_faces.reshape(-1), return_inverse=True)
        local = trimesh.Trimesh(vertices=positions[used_vertices],
                                faces=inverse.reshape((-1, 3)), process=True)
        if len(local.faces):
            local.update_faces(local.unique_faces())
            local.remove_unreferenced_vertices()
        if len(local.faces) > 256:
            points, triangles = fast_simplification.simplify(
                np.asarray(local.vertices, dtype=np.float64),
                np.asarray(local.faces, dtype=np.int32),
                target_reduction=reduction,
                preserve_border=preserve_border,
            )
            local_vertices = np.asarray(points, dtype=np.float64)
            local_faces = np.asarray(triangles, dtype=np.int64)
        else:
            local_vertices = np.asarray(local.vertices, dtype=np.float64)
            local_faces = np.asarray(local.faces, dtype=np.int64)
        if len(local_faces) == 0:
            continue
        local_normals = compute_vertex_normals(local_vertices, local_faces)
        vertices_out.append(local_vertices.astype(np.float32))
        faces_out.append(local_faces + vertex_offset)
        colors_out.append(np.tile(color.astype(np.float32) / 255.0, (len(local_vertices), 1)))
        normals_out.append(local_normals)
        vertex_offset += len(local_vertices)
    if not faces_out:
        raise RuntimeError(f"Color-aware reduction removed all faces: {path}")
    merged_vertices = np.vstack(vertices_out)
    merged_faces = np.vstack(faces_out)
    merged_colors = np.vstack(colors_out)
    merged_normals = np.vstack(normals_out)
    temp = path.with_suffix(".reduced.glb")
    write_glb(temp, merged_vertices, merged_normals, merged_colors, merged_faces)
    temp.replace(path)
    return {"file": path.name, "triangles_before": before, "triangles_after": len(merged_faces),
            "reduction": round(1.0-len(merged_faces)/before,5), "vertices_after": len(merged_vertices),
            "bytes": path.stat().st_size, "color_groups": len(unique_colors)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("map_directory")
    parser.add_argument("--target-reduction", type=float, default=0.8)
    args = parser.parse_args()
    if not 0.0 < args.target_reduction < 0.95:
        raise SystemExit("target reduction must be between 0 and 0.95")
    root = Path(args.map_directory)
    report_path = root / "map-build-report.json"
    map_path = root / "map.json"
    manifest_path = root / "manifest.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    map_data = json.loads(map_path.read_text(encoding="utf-8"))
    results = [reduce_mesh(mesh, args.target_reduction) for mesh in sorted((root/"meshes").glob("*.glb"))]
    total_before = sum(x["triangles_before"] for x in results)
    total_after = sum(x["triangles_after"] for x in results)
    total_bytes = sum(x["bytes"] for x in results)
    by_name = {x["file"]:x for x in results}

    # Add distance LODs only for unusually dense model variants. The high-detail
    # meshes remain untouched as the near-field version; low LODs are separate assets.
    lod_results = []
    lod_placement_count = 0
    for variant in report.get("variants", []):
        if int(variant.get("triangles", 0)) < 500_000:
            continue
        source_mesh = root / variant["file"]
        lod_name = source_mesh.stem + "_lod.glb"
        lod_path = source_mesh.with_name(lod_name)
        shutil.copyfile(source_mesh, lod_path)
        lod_result = reduce_mesh(lod_path, 0.8, preserve_border=False)
        lod_mesh_id = str(variant["mesh_id"]) + "_lod"
        lod_result["mesh_id"] = lod_mesh_id
        lod_result["source_mesh_id"] = variant["mesh_id"]
        lod_results.append(lod_result)
        map_data["mesh_files"][lod_mesh_id] = "meshes/" + lod_name
        for placement in map_data.get("placements", []):
            if placement.get("mesh_id") == variant["mesh_id"]:
                placement["lod_mesh_id"] = lod_mesh_id
                placement["lod_distance_m"] = 100.0
                placement["lod_scale"] = 1.0
                lod_placement_count += 1

    lod_triangles = sum(x["triangles_after"] for x in lod_results)
    lod_bytes = sum(x["bytes"] for x in lod_results)
    map_data["lod_mesh_count"] = len(lod_results)
    map_data["lod_placement_count"] = lod_placement_count
    map_data["lod_distance_m"] = 100.0
    map_path.write_text(json.dumps(map_data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for item in report.get("variants", []):
        match = by_name.get(Path(item["file"]).name)
        if match:
            item["triangles_before_mobile_reduction"] = item["triangles"]
            item["triangles"] = match["triangles_after"]
            item["bytes"] = match["bytes"]
    for chunk in report.get("voxbox_chunks", []):
        match = by_name.get(Path(chunk["file"]).name)
        if match:
            chunk["triangles_before_mobile_reduction"] = chunk["triangles"]
            chunk["triangles"] = match["triangles_after"]
            chunk["bytes"] = match["bytes"]

    report["triangles_before_mobile_reduction"] = total_before
    report["triangles"] = total_after
    report["lod_meshes"] = lod_results
    report["lod_mesh_count"] = len(lod_results)
    report["lod_placement_count"] = lod_placement_count
    report["lod_total_triangles"] = lod_triangles
    report["lod_total_bytes"] = lod_bytes
    report["mesh_bytes"] = total_bytes + lod_bytes
    report["vertices"] = sum(x["vertices_after"] for x in results) + sum(x["vertices_after"] for x in lod_results)
    report["mobile_reduction"] = {
        "target_reduction": args.target_reduction,
        "actual_reduction": round(1.0-total_after/max(1,total_before),5),
        "mesh_count": len(results),
        "lod_target_reduction": 0.8,
        "lod_mesh_count": len(lod_results),
        "lod_actual_reduction": round(1.0-lod_triangles/max(1,sum(x["triangles_before"] for x in lod_results)),5) if lod_results else 0.0
    }

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["mesh_count"] = len(map_data["mesh_files"])
    manifest["lod_mesh_count"] = len(lod_results)
    manifest["lod_placement_count"] = lod_placement_count
    manifest["lod_distance_m"] = 100.0
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "mesh_count": len(map_data["mesh_files"]),
        "triangles_before": total_before,
        "triangles_after": total_after,
        "actual_reduction": report["mobile_reduction"]["actual_reduction"],
        "lod_mesh_count": len(lod_results),
        "lod_placement_count": lod_placement_count,
        "lod_triangles": lod_triangles,
        "lod_bytes": lod_bytes,
        "mesh_bytes": total_bytes + lod_bytes
    }, ensure_ascii=False))
    zip_path = root.parent / "widestreet-godot-stage2.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(root.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(root).as_posix())
    print("OPTIMIZED_PACKAGE_BYTES=", zip_path.stat().st_size)


if __name__ == "__main__":
    main()
