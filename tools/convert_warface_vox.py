#!/usr/bin/env python3
"""Build a deterministic intermediate scene description from a Warface VOX/XML map.

This is deliberately an importer stage, not a claim that the source game XML is
fully reproduced. Unknown source components are retained in diagnostics.
"""
from __future__ import annotations
import argparse, json, math, posixpath, re, struct, zipfile
from collections import Counter
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET

MAX_VOX_BYTES = 128 * 1024 * 1024
MAX_XML_DEPTH = 32
MAX_INSTANCES = 100_000

def normpath(p: str) -> str:
    p = p.strip().replace("\\", "/")
    p = re.sub(r"^.*?(?=MOD/)", "", p, flags=re.I)
    while p.startswith("./"): p = p[2:]
    return posixpath.normpath(p).lstrip("/")

def normalize_xml(raw: bytes) -> ET.Element:
    text = raw.decode("utf-8-sig", errors="strict")
    text = re.sub(r'(?<![A-Za-z0-9_:.-])([0-9][A-Za-z0-9_.:-]*)(\s*=)', r'attr_\1\2', text)
    return ET.fromstring(text)

def chunks(buf: bytes, start: int, end: int):
    pos = start
    while pos + 12 <= end:
        cid = buf[pos:pos+4].decode("ascii", "replace")
        clen, children = struct.unpack_from("<II", buf, pos+4)
        c0 = pos + 12
        c1 = c0 + clen
        e1 = c1 + children
        if e1 > end or e1 < c1:
            raise ValueError(f"invalid {cid} chunk bounds at {pos}")
        yield cid, buf[c0:c1], (c1, e1) if children else None
        pos = e1
    if pos != end:
        raise ValueError(f"{end-pos} trailing bytes in chunk stream")

class VoxCursor:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def i32(self):
        if self.pos + 4 > len(self.data):
            raise ValueError("truncated VOX scene node integer")
        value = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return value

    def string(self):
        size = self.i32()
        if size < 0 or self.pos + size > len(self.data):
            raise ValueError("invalid VOX scene node string length")
        value = self.data[self.pos:self.pos+size].decode("utf-8", errors="strict")
        self.pos += size
        return value

    def dictionary(self):
        count = self.i32()
        if count < 0 or count > 100_000:
            raise ValueError("invalid VOX scene node dictionary size")
        result = {}
        for _ in range(count):
            key, value = self.string(), self.string()
            result[key] = value
        return result

    def finish(self):
        if self.pos != len(self.data):
            raise ValueError(f"{len(self.data)-self.pos} trailing bytes in VOX scene node")

def decode_vox_rotation(value):
    packed = int(value)
    if packed < 0 or packed > 255:
        raise ValueError(f"invalid packed VOX rotation: {value!r}")
    row0 = packed & 0x3
    row1 = (packed >> 2) & 0x3
    if row0 > 2 or row1 > 2 or row0 == row1:
        raise ValueError(f"invalid VOX rotation axes: {value!r}")
    row2 = next(axis for axis in range(3) if axis not in (row0, row1))
    axes = (row0, row1, row2)
    matrix = [[0, 0, 0] for _ in range(3)]
    for row, axis_index in enumerate(axes):
        sign = -1 if packed & (1 << (4 + row)) else 1
        matrix[row][axis_index] = sign
    return matrix

def decode_vox_node(cid, payload):
    cur = VoxCursor(payload)
    node = {"type": cid, "raw_hex": payload.hex()}
    node["node_id"] = cur.i32()
    node["attributes"] = cur.dictionary()
    if cid == "nTRN":
        if "_frm_t" in node["attributes"]:
            node["base_translation"] = list(vec3(node["attributes"]["_frm_t"]))
        if "_frm_r" in node["attributes"]:
            node["base_rotation_matrix_3x3"] = decode_vox_rotation(node["attributes"]["_frm_r"])
        node["child_node_id"] = cur.i32()
        node["reserved_id"] = cur.i32()
        node["layer_id"] = cur.i32()
        frame_count = cur.i32()
        if frame_count < 0 or frame_count > 100_000:
            raise ValueError("invalid nTRN frame count")
        node["frames"] = [cur.dictionary() for _ in range(frame_count)]
        for frame in node["frames"]:
            if "_t" in frame:
                frame["translation"] = list(vec3(frame["_t"]))
            if "_r" in frame:
                frame["rotation_code_raw"] = frame["_r"]
                frame["rotation_matrix_3x3"] = decode_vox_rotation(frame["_r"])
    elif cid == "nGRP":
        count = cur.i32()
        if count < 0 or count > 100_000:
            raise ValueError("invalid nGRP child count")
        node["child_node_ids"] = [cur.i32() for _ in range(count)]
    elif cid == "nSHP":
        count = cur.i32()
        if count < 0 or count > 100_000:
            raise ValueError("invalid nSHP model count")
        node["models"] = []
        for _ in range(count):
            node["models"].append({"model_id": cur.i32(), "attributes": cur.dictionary()})
    cur.finish()
    return node

def decode_vox_material(payload):
    cur = VoxCursor(payload)
    material_id = cur.i32()
    properties = cur.dictionary()
    cur.finish()
    return {"material_id": material_id, "properties": properties, "raw_hex": payload.hex()}

def decode_vox_layer(payload):
    cur = VoxCursor(payload)
    layer_id = cur.i32()
    attributes = cur.dictionary()
    reserved_id = cur.i32()
    cur.finish()
    return {"layer_id": layer_id, "attributes": attributes, "reserved_id": reserved_id, "raw_hex": payload.hex()}

def parse_vox(data: bytes):
    if len(data) > MAX_VOX_BYTES or len(data) < 20 or data[:4] != b"VOX ":
        raise ValueError("invalid or oversized MagicaVoxel file")
    version = struct.unpack_from("<I", data, 4)[0]
    root = list(chunks(data, 8, len(data)))
    main = next((x for x in root if x[0] == "MAIN"), None)
    if main is None or main[2] is None:
        raise ValueError("MAIN chunk missing")
    result = {"version": version, "models": [], "nodes": [], "materials": [], "layers": [],
              "render_objects": [], "cameras": [], "color_names": [], "index_map": None, "pack_model_count": None}
    palette = None
    result["palette_chunks"] = []
    result["warnings"] = []
    def walk(start, end):
        nonlocal palette
        for cid, payload, child_range in chunks(data, start, end):
            if cid == "SIZE" and len(payload) >= 12:
                result["models"].append({"size": list(struct.unpack_from("<iii", payload, 0)), "voxels": []})
            elif cid == "XYZI" and len(payload) >= 4:
                count = struct.unpack_from("<I", payload, 0)[0]
                if count > 20_000_000 or len(payload) != 4 + count*4:
                    raise ValueError("invalid XYZI voxel count")
                if not result["models"]:
                    raise ValueError("XYZI without SIZE")
                vox = result["models"][-1]["voxels"]
                vox.extend([list(payload[i:i+4]) for i in range(4, len(payload), 4)])
            elif cid == "RGBA":
                # MagicaVoxel's standard RGBA chunk is 256 RGBA entries (1024 bytes).
                # Some source packs contain non-standard/truncated palette chunks.
                # Preserve those bytes for later inspection instead of aborting the
                # entire map conversion or silently inventing palette colours.
                result["palette_chunks"].append({"bytes": len(payload), "raw_hex": payload.hex()})
                if len(payload) == 1024:
                    palette = [list(payload[i:i+4]) for i in range(0, 1024, 4)]
                    result["palette"] = palette
                elif len(payload) == 768:
                    palette = [list(payload[i:i+3]) + [255] for i in range(0, 768, 3)]
                    result["palette"] = palette
                    result["warnings"].append("Non-standard 768-byte RGB palette converted to opaque RGBA.")
                else:
                    result["warnings"].append(f"Non-standard RGBA chunk length {len(payload)} bytes preserved raw; palette decoding skipped.")
            elif cid in ("nTRN", "nGRP", "nSHP"):
                node = decode_vox_node(cid, payload)
                node["children_bytes"] = child_range[1]-child_range[0] if child_range else 0
                result["nodes"].append(node)
            elif cid == "MATL":
                result["materials"].append(decode_vox_material(payload))
            elif cid == "LAYR":
                result["layers"].append(decode_vox_layer(payload))
            elif cid == "rOBJ":
                cur = VoxCursor(payload)
                result["render_objects"].append(cur.dictionary())
                cur.finish()
            elif cid == "rCAM":
                cur = VoxCursor(payload)
                camera_id = cur.i32()
                result["cameras"].append({"camera_id": camera_id, "attributes": cur.dictionary()})
                cur.finish()
            elif cid == "NOTE":
                cur = VoxCursor(payload)
                count = cur.i32()
                if count < 0 or count > 100_000:
                    raise ValueError("invalid VOX NOTE color-name count")
                result["color_names"].extend(cur.string() for _ in range(count))
                cur.finish()
            elif cid == "IMAP":
                if len(payload) == 1024:
                    result["index_map"] = list(struct.unpack("<256i", payload))
                else:
                    result["warnings"].append(f"Non-standard IMAP chunk length {len(payload)} bytes preserved raw.")
                    result.setdefault("raw_optional_chunks", []).append({"type": cid, "raw_hex": payload.hex()})
            elif cid == "PACK":
                if len(payload) == 4:
                    result["pack_model_count"] = struct.unpack("<i", payload)[0]
                else:
                    result["warnings"].append(f"Non-standard PACK chunk length {len(payload)} bytes preserved raw.")
                    result.setdefault("raw_optional_chunks", []).append({"type": cid, "raw_hex": payload.hex()})
            if child_range:
                walk(*child_range)
    walk(*main[2])
    node_ids = [n["node_id"] for n in result["nodes"]]
    known_node_ids = set(node_ids)
    missing_node_refs = []
    missing_model_refs = []
    for node in result["nodes"]:
        refs = ([node["child_node_id"]] if node["type"] == "nTRN" else
                node.get("child_node_ids", []) if node["type"] == "nGRP" else [])
        missing_node_refs.extend({"node_id": node["node_id"], "ref": ref} for ref in refs if ref not in known_node_ids)
        if node["type"] == "nSHP":
            missing_model_refs.extend({"node_id": node["node_id"], "model_id": item["model_id"]}
                                      for item in node["models"] if item["model_id"] < 0 or item["model_id"] >= len(result["models"]))
    result["node_graph_diagnostics"] = {
        "node_count": len(result["nodes"]),
        "duplicate_node_ids": sorted(k for k, v in Counter(node_ids).items() if v > 1),
        "missing_node_references": missing_node_refs,
        "missing_model_references": missing_model_refs,
    }
    return result

def archive_index(z):
    return {n.replace("\\", "/").casefold(): n for n in z.namelist()}

def resolve(zindex, map_root, ref):
    p = normpath(ref)
    options = [p, posixpath.join(map_root, p)]
    if p.casefold().startswith("mod/"):
        options.append(posixpath.join(map_root, p[4:]))
    for o in options:
        hit = zindex.get(posixpath.normpath(o).casefold())
        if hit: return hit
    suffix = "/" + (p[4:] if p.casefold().startswith("mod/") else p).casefold()
    matches = [v for k, v in zindex.items() if k.endswith(suffix)]
    return matches[0] if len(matches) == 1 else None

def vec3(value):
    if not value:
        return (0.0, 0.0, 0.0)
    parts = [float(x) for x in value.replace(",", " ").split()]
    if len(parts) != 3 or not all(math.isfinite(x) for x in parts):
        raise ValueError(f"invalid 3D vector: {value!r}")
    return tuple(parts)

def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw*bx + ax*bw + ay*bz - az*by,
        aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw,
        aw*bw - ax*bx - ay*by - az*bz,
    )

def quat_rotate(q, v):
    qv = (q[0], q[1], q[2])
    # q * (v, 0) * conjugate(q), expanded without temporary allocations.
    tx = 2.0 * (qv[1]*v[2] - qv[2]*v[1])
    ty = 2.0 * (qv[2]*v[0] - qv[0]*v[2])
    tz = 2.0 * (qv[0]*v[1] - qv[1]*v[0])
    return (
        v[0] + q[3]*tx + qv[1]*tz - qv[2]*ty,
        v[1] + q[3]*ty + qv[2]*tx - qv[0]*tz,
        v[2] + q[3]*tz + qv[0]*ty - qv[1]*tx,
    )

def quat_euler_teardown(value):
    x, y, z = vec3(value)
    def axis(axis_index, degrees):
        half = math.radians(degrees) * 0.5
        s, co = math.sin(half), math.cos(half)
        q = [0.0, 0.0, 0.0, co]
        q[axis_index] = s
        return tuple(q)
    # Teardown's documented application order is Y, then Z, then X.
    # With standard Hamilton quaternions acting on column vectors, the
    # equivalent composite is qX * qZ * qY.
    q = quat_mul(quat_mul(axis(0, x), axis(2, z)), axis(1, y))
    length = math.sqrt(sum(v*v for v in q))
    return tuple(v/length for v in q)

def parse_numeric_scale(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None

def compose_source_transform(chain):
    pos = (0.0, 0.0, 0.0)
    rot = (0.0, 0.0, 0.0, 1.0)
    scale_chain = []
    for local in chain:
        local_pos = vec3(local.get("pos"))
        local_rot = quat_euler_teardown(local.get("rot"))
        rotated = quat_rotate(rot, local_pos)
        pos = tuple(pos[i] + rotated[i] for i in range(3))
        rot = quat_mul(rot, local_rot)
        scale = local.get("scale")
        if scale is not None:
            scale_chain.append(scale)
    return {
        "pos": [round(v, 9) for v in pos],
        "rot_quaternion_xyzw": [round(v, 12) for v in rot],
        "non_transform_scale_attributes_raw": scale_chain,
        "scale_applied_to_rigid_transform": False,
    }

def attrs(el):
    return {k: v for k, v in el.attrib.items()}

def convert(zip_path, map_xml, output):
    with zipfile.ZipFile(zip_path) as z:
        idx = archive_index(z)
        map_entry = next((v for k,v in idx.items() if k.endswith("/"+map_xml.casefold()) or k == map_xml.casefold()), None)
        if not map_entry:
            raise FileNotFoundError(f"map XML not found: {map_xml}")
        root_dir = map_entry.rsplit("/", 1)[0]
        models, placements, model_placements, unresolved, external_dependencies, source_components, unsupported = {}, [], [], [], [], [], Counter()
        transform_warnings = []

        def local_transform(a, source, tag):
            # Only 3D vectors are treated as positional transforms. Other source
            # properties named "pos" remain in raw attributes and are reported.
            pos = a.get("pos")
            rot = a.get("rot")
            if pos is not None:
                try:
                    vec3(pos)
                except (ValueError, TypeError):
                    transform_warnings.append({"source": source, "tag": tag, "field": "pos", "raw": pos,
                                               "reason": "not a three-component vector; retained as source attribute"})
                    pos = None
            if rot is not None:
                try:
                    vec3(rot)
                except (ValueError, TypeError):
                    transform_warnings.append({"source": source, "tag": tag, "field": "rot", "raw": rot,
                                               "reason": "not a three-component Euler vector; retained as source attribute"})
                    rot = None
            return {"pos": pos, "rot": rot, "scale": a.get("scale")}

        def visit_xml(entry, transform_chain=None, stack=None, depth=0, via_instance=None):
            if transform_chain is None:
                transform_chain = []
            if stack is None:
                stack = set()
            if depth > MAX_XML_DEPTH:
                raise ValueError("prefab recursion depth limit")
            if entry in stack:
                placements.append({"kind":"prefab_cycle","source":entry,"prefab_path":entry})
                return
            stack = set(stack)
            stack.add(entry)
            doc = normalize_xml(z.read(entry))

            def walk(el, chain, parent_tags=None):
                if parent_tags is None:
                    parent_tags = []
                tag = el.tag.casefold()
                a = attrs(el)
                local = local_transform(a, entry, tag)
                next_chain = chain
                if any(v is not None for v in local.values()):
                    next_chain = chain + [local]

                if tag == "vox":
                    ref = next((v for k,v in a.items() if k.casefold() in ("file","path","vox")), "")
                    if ref:
                        resolved = resolve(idx, root_dir, ref)
                        if not resolved:
                            record = {"source":entry,"ref":ref,"tag":tag,"attributes":a,"parent_tags":parent_tags,
                                      "transform_chain":next_chain,"source_world_transform":compose_source_transform(next_chain),
                                      "via_instance":via_instance}
                            if ref.replace("\\", "/").casefold().startswith("built-in/"):
                                external_dependencies.append(record)
                            else:
                                unresolved.append(record)
                        else:
                            if resolved not in models:
                                models[resolved] = parse_vox(z.read(resolved))
                            model_placements.append({
                                "model_path": resolved,
                                "source_xml": entry,
                                "source_tag": tag,
                                "attributes": a,
                                "transform_chain": next_chain,
                                "source_world_transform": compose_source_transform(next_chain),
                                "model_scale": parse_numeric_scale(a.get("scale")),
                                "model_scale_raw": a.get("scale"),
                                "via_instance": via_instance
                            })
                elif tag == "voxbox":
                    brush_ref = str(a.get("brush", ""))
                    if brush_ref.casefold() == "hole":
                        brush_kind = "hole"
                    elif brush_ref.replace("\\", "/").casefold().startswith("built-in/"):
                        brush_kind = "external"
                        external_dependencies.append({"source":entry,"ref":brush_ref,"tag":tag,"attributes":a,"parent_tags":parent_tags,
                                                      "transform_chain":next_chain,"source_world_transform":compose_source_transform(next_chain),
                                                      "via_instance":via_instance})
                    elif brush_ref:
                        brush_kind = "voxel_pattern"
                    elif a.get("material"):
                        brush_kind = "material"
                    else:
                        brush_kind = "unsupported"
                    brush_path = resolve(idx, root_dir, brush_ref) if brush_ref and brush_kind == "voxel_pattern" else None
                    if brush_kind == "voxel_pattern" and not brush_path:
                        record = {"source":entry,"ref":brush_ref,"tag":tag,"attributes":a,"parent_tags":parent_tags}
                        unresolved.append(record)
                    elif brush_path and brush_path not in models:
                        models[brush_path] = parse_vox(z.read(brush_path))
                    placements.append({
                        "kind":"voxbox",
                        "attributes":a,
                        "source":entry,
                        "brush_ref":brush_ref,
                        "brush_kind":brush_kind,
                        "brush_model_path":brush_path,
                        "transform_chain":next_chain,
                        "source_world_transform":compose_source_transform(next_chain)
                    })
                elif tag == "instance":
                    ref = next((v for k,v in a.items() if k.casefold()=="file"), "")
                    if ref:
                        resolved = resolve(idx, root_dir, ref)
                        placements.append({"kind":"instance","prefab_ref":ref,"prefab_path":resolved,"attributes":a,"source":entry,"transform_chain":next_chain,"source_world_transform":compose_source_transform(next_chain)})
                        if len(placements) > MAX_INSTANCES:
                            raise ValueError("instance limit exceeded")
                        if not resolved:
                            record = {"source":entry,"ref":ref}
                            if ref.replace("\\", "/").casefold().startswith("built-in/"):
                                external_dependencies.append(record)
                            else:
                                unresolved.append(record)
                        elif resolved.casefold().endswith(".xml"):
                            visit_xml(resolved, next_chain, stack, depth+1, {"ref":ref,"path":resolved,"attributes":a,"source":entry})
                    return
                elif tag in ("spawnpoint","location","environment","water","rope","joint","script"):
                    placements.append({"kind":tag,"attributes":a,"source":entry,"transform_chain":next_chain,"source_world_transform":compose_source_transform(next_chain)})
                elif tag not in ("scene","group","parameters","compound","voxscript"):
                    unsupported[tag] += 1
                    source_components.append({
                        "kind": tag,
                        "attributes": a,
                        "source": entry,
                        "parent_tags": parent_tags,
                        "transform_chain": next_chain,
                        "source_world_transform": compose_source_transform(next_chain),
                        "child_tags": [child.tag.casefold() for child in list(el)]
                    })

                for child in list(el):
                    walk(child, next_chain, parent_tags + [tag])

            walk(doc, transform_chain)

        visit_xml(map_entry)
        out = {
            "format":"hero-strike-intermediate-scene-v3",
            "source_map":map_entry,
            "source_archive":PurePosixPath(zip_path).name,
            "prefab_xml_count":sum(1 for p in placements if p.get("prefab_path","").casefold().endswith(".xml")),
            "placements":placements,
            "model_placements":model_placements,
            "source_components":source_components,
            "models":{PurePosixPath(k).as_posix():v for k,v in models.items()},
            "unresolved":unresolved,
            "external_dependencies":external_dependencies,
            "transform_warnings":transform_warnings,
            "unsupported_xml_tags":dict(unsupported),
            "notes":[
                "Prefab XML is expanded per instance; repeated prefab placements are retained.",
                "Source world transforms are composed from parent-to-child XML transforms using Teardown's documented Y-Z-X Euler convention and parent-transform multiplication.",
                "Rigid transforms exclude source-specific scale properties; voxel scale is emitted separately as model_scale, while other scale attributes remain raw."
                "Each VOX occurrence is associated with its source XML and full raw transform chain.",
                "Unknown source components are retained with attributes, ancestry, child tags and raw transform chains.",
                "Euler transform composition and source-game material semantics are not guessed; they require validation in the Godot adapter.",
                "This output is not yet a playable Godot scene."
            ]
        }
        with open(output,"w",encoding="utf-8") as f:
            json.dump(out,f,ensure_ascii=False,separators=(",",":"))
        print(json.dumps({
            "output":output,
            "models":len(models),
            "placements":len(placements),
            "model_placements":len(model_placements),
            "preserved_source_components":len(source_components),
            "unresolved_internal_references":len(unresolved),
            "external_dependency_references":len(external_dependencies),
            "external_dependency_types":sorted({x["ref"] for x in external_dependencies}),
            "transform_warnings":len(transform_warnings),
            "unsupported_tags":dict(unsupported)
        },ensure_ascii=False))

if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("map_xml",help="path or filename of map XML inside ZIP")
    ap.add_argument("-o","--output",default="widestreet-intermediate.json")
    args=ap.parse_args()
    convert(args.archive,args.map_xml,args.output)
