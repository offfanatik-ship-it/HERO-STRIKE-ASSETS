#!/usr/bin/env python3
"""Extract global rest-pose joint coordinates for Sung Jin-Woo and KinemIQ humanoid."""
from __future__ import annotations
import argparse, json
from pathlib import Path


def read_glb(path: Path):
    raw = path.read_bytes()
    if raw[:4] != b"glTF":
        raise RuntimeError(f"Not a GLB 2.0 file: {path}")
    offset = 12
    while offset + 8 <= len(raw):
        size = int.from_bytes(raw[offset:offset+4], "little")
        kind = int.from_bytes(raw[offset+4:offset+8], "little")
        offset += 8
        chunk = raw[offset:offset+size]
        offset += size
        if kind == 0x4E4F534A:
            return json.loads(chunk.decode("utf-8").rstrip("\x00 \t\r\n"))
    raise RuntimeError(f"GLB JSON chunk missing: {path}")


def identity4():
    return [[1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]


def matmul4(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def local_matrix(node):
    if "matrix" in node:
        values = node["matrix"]
        return [[float(values[c * 4 + r]) for c in range(4)] for r in range(4)]
    tx, ty, tz = node.get("translation", [0.0, 0.0, 0.0])
    x, y, z, w = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    sx, sy, sz = node.get("scale", [1.0, 1.0, 1.0])
    rotation = [
        [1.0 - 2.0*(y*y + z*z), 2.0*(x*y - z*w), 2.0*(x*z + y*w)],
        [2.0*(x*y + z*w), 1.0 - 2.0*(x*x + z*z), 2.0*(y*z - x*w)],
        [2.0*(x*z - y*w), 2.0*(y*z + x*w), 1.0 - 2.0*(x*x + y*y)],
    ]
    result = identity4()
    for r in range(3):
        for c, scale in enumerate((sx, sy, sz)):
            result[r][c] = rotation[r][c] * scale
    result[0][3], result[1][3], result[2][3] = float(tx), float(ty), float(tz)
    return result


def profile(path: Path):
    doc = read_glb(path)
    nodes = doc.get("nodes", [])
    parents = {}
    for parent, node in enumerate(nodes):
        for child in node.get("children", []):
            parents[child] = parent
    cache = {}

    def world(index):
        if index in cache:
            return cache[index]
        local = local_matrix(nodes[index])
        parent = parents.get(index)
        result = local if parent is None else matmul4(world(parent), local)
        cache[index] = result
        return result

    def world_position(index):
        matrix = world(index)
        return [matrix[0][3], matrix[1][3], matrix[2][3]]

    skins = []
    joint_indices = set()
    for skin_index, skin in enumerate(doc.get("skins", [])):
        joints = []
        for index in skin.get("joints", []):
            joint_indices.add(index)
            wm = world(index)
            wt = [wm[0][3], wm[1][3], wm[2][3]]
            parent = parents.get(index)
            children = [c for c in nodes[index].get("children", []) if c in skin.get("joints", [])]
            joints.append({
                "index": index,
                "name": nodes[index].get("name", f"node_{index}"),
                "parent_index": parent,
                "parent_name": nodes[parent].get("name", f"node_{parent}") if parent is not None else None,
                "children": [{"index": c, "name": nodes[c].get("name", f"node_{c}")} for c in children],
                "local_translation": nodes[index].get("translation", [0, 0, 0]),
                "global_position": wt,
                "global_matrix": wm,
            })
        skins.append({"skin_index": skin_index, "name": skin.get("name", ""), "joint_count": len(joints), "joints": joints})

    animated_node_indices = set()
    animation_tracks = []
    for animation in doc.get("animations", []):
        for channel in animation.get("channels", []):
            target = channel.get("target", {})
            node_index = target.get("node")
            if isinstance(node_index, int) and 0 <= node_index < len(nodes):
                animated_node_indices.add(node_index)
                animation_tracks.append({
                    "animation": animation.get("name", "unnamed"),
                    "node_index": node_index,
                    "node_name": nodes[node_index].get("name", f"node_{node_index}"),
                    "path": target.get("path", ""),
                })
    all_nodes = []
    for index, node in enumerate(nodes):
        if index not in joint_indices and index not in animated_node_indices:
            continue
        wm = world(index)
        wt = [wm[0][3], wm[1][3], wm[2][3]]
        parent = parents.get(index)
        all_nodes.append({
            "index": index,
            "name": node.get("name", f"node_{index}"),
            "parent_index": parent,
            "parent_name": nodes[parent].get("name", f"node_{parent}") if parent is not None else None,
            "children": [{"index": c, "name": nodes[c].get("name", f"node_{c}")} for c in node.get("children", [])],
            "local_translation": node.get("translation", [0, 0, 0]),
            "global_position": wt,
            "global_matrix": wm,
            "is_skin_joint": index in joint_indices,
            "is_animation_target": index in animated_node_indices,
        })

    mesh_nodes = []
    for index, node in enumerate(nodes):
        if "mesh" not in node:
            continue
        mesh_index = node["mesh"]
        mesh = doc.get("meshes", [])[mesh_index]
        position_bounds = []
        for primitive in mesh.get("primitives", []):
            accessor_index = primitive.get("attributes", {}).get("POSITION")
            if isinstance(accessor_index, int):
                accessor = doc.get("accessors", [])[accessor_index]
                position_bounds.append({"min": accessor.get("min"), "max": accessor.get("max"), "count": accessor.get("count")})
        mesh_nodes.append({
            "node_index": index,
            "node_name": node.get("name", f"node_{index}"),
            "mesh_name": mesh.get("name", f"mesh_{mesh_index}"),
            "skin_index": node.get("skin"),
            "global_matrix": world(index),
            "primitive_position_bounds": position_bounds,
        })
    points = [j["global_position"] for skin in skins for j in skin["joints"]]
    bounds = None
    if points:
        bounds = {
            "min": [min(p[i] for p in points) for i in range(3)],
            "max": [max(p[i] for p in points) for i in range(3)],
        }
    return {
        "file": path.name,
        "node_count": len(nodes),
        "skin_count": len(skins),
        "joint_count": len(joint_indices),
        "skins": skins,
        "nodes": all_nodes,
        "mesh_nodes": mesh_nodes,
        "joint_bounds": bounds,
        "animation_names": [a.get("name", "unnamed") for a in doc.get("animations", [])],
        "animation_tracks": animation_tracks,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--motion", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = {
        "schema": 1,
        "method": "GLB node hierarchy with recursively composed global rest-pose transforms",
        "target_character": profile(args.target),
        "canonical_humanoid_motion": profile(args.motion),
        "limitations": [
            "Coordinates are rest-pose node origins, not Blender bone head/tail geometry.",
            "Spatial candidates must still be reviewed for limb side, parent hierarchy and rendered deformation.",
            "No automatic bone assignments are made by this inspection script."
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "target_skins": report["target_character"]["skin_count"],
        "target_joints": report["target_character"]["joint_count"],
        "motion_skins": report["canonical_humanoid_motion"]["skin_count"],
        "motion_joints": report["canonical_humanoid_motion"]["joint_count"],
        "output": str(args.output),
    }, indent=2))
    print("SUNG_JIN_WOO_GLOBAL_REST_POSE_PROFILE_OK")


if __name__ == "__main__":
    main()
