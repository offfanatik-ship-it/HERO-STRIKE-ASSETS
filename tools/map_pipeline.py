#!/usr/bin/env python3
"""Strict map pipeline. It never writes a manifest for an unverified scene."""
from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, zipfile
from pathlib import Path
from urllib.request import Request, urlopen
import boto3
import trimesh
from lxml import etree
from glb_scene_utils import transformed_meshes, assert_scene_bounds, build_lod_scene
from vox_mesh import vox_models_to_scenes
from vox_resource_inventory import inventory_vox_resources
from scene_transform_inventory import inspect_xml
from xml_scene_graph import resolve_xml_graph

ROOT = Path("work")
SOURCES = {
    "warface-voxel-widestreet": "3601800503__TDWF__Widestreet_____Warface_Voxel.zip",
    "factory-new-year": "Factory_New_Year.zip",
}
TITLES = {
    "warface-voxel-widestreet": "Warface Voxel Widestreet",
    "factory-new-year": "Factory New Year",
}
SCENE_ENTRYPOINTS = {
    "warface-voxel-widestreet": "ffa_widestreet.xml",
    "factory-new-year": "main1.xml",
}
BUDGETS = {"high": 150000, "medium": 75000, "low": 35000}
SCALE = 1.0

def s3(access="read"):
    key_id = os.getenv(f"NEON_{access.upper()}_ACCESS_KEY_ID")
    secret = os.getenv(f"NEON_{access.upper()}_SECRET_ACCESS_KEY")
    required = ["AWS_ENDPOINT_URL_S3", "AWS_REGION", "NEON_BUCKET"]
    missing = [k for k in required if not os.getenv(k)]
    if not key_id: missing.append(f"NEON_{access.upper()}_ACCESS_KEY_ID")
    if not secret: missing.append(f"NEON_{access.upper()}_SECRET_ACCESS_KEY")
    if missing:
        raise RuntimeError("Missing GitHub Secrets mapped to: " + ", ".join(missing))
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"],
        region_name=os.environ["AWS_REGION"],
        aws_access_key_id=key_id,
        aws_secret_access_key=secret,
        config=Config(s3={"addressing_style":"path"},
                      retries={"mode":"standard","total_max_attempts":1},
                      connect_timeout=15, read_timeout=60,
                      max_pool_connections=2))

def download():
    """Fetch only the two pinned source objects; back off on account-level throttling."""
    import random, time
    from datetime import datetime, timezone
    from email.utils import parsedate_to_datetime
    from urllib.parse import quote
    from urllib.error import HTTPError, URLError

    expected_sources = {
        "3601800503__TDWF__Widestreet_____Warface_Voxel.zip": {
            "size": 160876855,
            "sha256": "4847fd5aa44e1359596ca8804f437b78da0347d8b5a8a91d1cee5690efa996ad",
        },
        "Factory_New_Year.zip": {
            "size": 61345817,
            "sha256": "c2ed1c5d78d6ff62a6777aeeaf5931e3ca0f7ed683f499d7a31cdb310de8defb",
        },
    }

    def retry_after_seconds(value):
        if not value:
            return None
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            try:
                dt = parsedate_to_datetime(value)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return max(0, int((dt - datetime.now(timezone.utc)).total_seconds()))
            except Exception:
                return None

    def pause(attempt, retry_after=None):
        base = min(60 * (2 ** attempt), 600)
        delay = max(base, retry_after or 0)
        delay = min(delay, 600)
        delay = int(delay * random.uniform(0.9, 1.1))
        print(f"Neon throttling backoff: {delay}s", flush=True)
        time.sleep(delay)

    def verify_file(path, meta):
        if not path.exists() or path.stat().st_size != meta["size"]:
            return False
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest() == meta["sha256"]

    client = s3("read")
    endpoint = os.environ["AWS_ENDPOINT_URL_S3"].rstrip("/")
    bucket = os.environ["NEON_BUCKET"]

    for mid, key in SOURCES.items():
        dest = ROOT / "source" / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        meta = expected_sources[key]

        if verify_file(dest, meta):
            print(f"Reusing verified cached source: {key} ({meta['size']} bytes, SHA-256 OK)", flush=True)
            continue
        if dest.exists():
            print(f"Discarding invalid/incomplete cache for {key}", flush=True)
            dest.unlink()

        last_error = None
        throttled = False
        for attempt in range(6):
            print(f"Authenticated Neon GET {attempt + 1}/6: {key}", flush=True)
            dest.unlink(missing_ok=True)
            try:
                response = client.get_object(Bucket=bucket, Key=key)
                remote_size = int(response.get("ContentLength", -1))
                if remote_size != meta["size"]:
                    response["Body"].close()
                    raise RuntimeError(f"Neon metadata size mismatch for {key}: {remote_size} != {meta['size']}")
                digest = hashlib.sha256()
                written = 0
                body = response["Body"]
                try:
                    with dest.open("wb") as stream:
                        while True:
                            chunk = body.read(1024 * 1024)
                            if not chunk:
                                break
                            stream.write(chunk)
                            digest.update(chunk)
                            written += len(chunk)
                finally:
                    body.close()
                actual_sha = digest.hexdigest()
                if written != meta["size"] or actual_sha != meta["sha256"]:
                    raise RuntimeError(f"Source integrity mismatch for {key}: bytes={written}, sha256={actual_sha}")
                print(f"Verified Neon source: {key} bytes={written} sha256={actual_sha}", flush=True)
                last_error = None
                break
            except Exception as exc:
                last_error = exc
                dest.unlink(missing_ok=True)
                response_data = getattr(exc, "response", {}) or {}
                error_data = response_data.get("Error", {}) if isinstance(response_data, dict) else {}
                meta_data = response_data.get("ResponseMetadata", {}) if isinstance(response_data, dict) else {}
                code = str(error_data.get("Code", ""))
                status = meta_data.get("HTTPStatusCode")
                headers = meta_data.get("HTTPHeaders", {}) or {}
                retry_after = retry_after_seconds(headers.get("retry-after") or headers.get("Retry-After"))
                throttled = code.lower() in {"slowdown", "throttling", "throttlingexception", "requestlimitexceeded"} or status in (429, 503)
                print(f"Neon GET failed for {key}: code={code or type(exc).__name__} http={status} throttled={throttled}", flush=True)
                if attempt < 5 and throttled:
                    pause(attempt, retry_after)
                    continue
                if attempt < 5 and not throttled:
                    # Only retry non-throttle failures a small number of times.
                    time.sleep(min(10 * (attempt + 1), 30))
                    continue
                break

        if last_error is None:
            continue

        # Do not issue a second public GET stream after an account-level SlowDown.
        if throttled:
            raise RuntimeError(
                f"Neon is rate-limiting this account for {key}; stopped after six bounded exponential-backoff attempts. "
                "No public-read retry was issued because it hits the same throttled storage endpoint."
            ) from last_error

        # Public-read is only a credential fallback, not a throttle bypass.
        public_url = endpoint + "/" + quote(bucket, safe="") + "/" + quote(key, safe="/")
        for attempt in range(2):
            print(f"Public-read fallback {attempt + 1}/2: {key}", flush=True)
            dest.unlink(missing_ok=True)
            try:
                request = Request(public_url, headers={"User-Agent": "HERO-STRIKE-map-builder/1.2"})
                digest = hashlib.sha256()
                written = 0
                with urlopen(request, timeout=60) as response, dest.open("wb") as stream:
                    remote_size = int(response.headers.get("Content-Length", "-1"))
                    if remote_size != meta["size"]:
                        raise RuntimeError(f"Public object size metadata mismatch for {key}: {remote_size}")
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        stream.write(chunk)
                        digest.update(chunk)
                        written += len(chunk)
                actual_sha = digest.hexdigest()
                if written != meta["size"] or actual_sha != meta["sha256"]:
                    raise RuntimeError(f"Public source integrity mismatch for {key}: bytes={written}, sha256={actual_sha}")
                print(f"Verified public-read source: {key} bytes={written} sha256={actual_sha}", flush=True)
                last_error = None
                break
            except (HTTPError, URLError, TimeoutError, OSError, RuntimeError) as exc:
                last_error = exc
                dest.unlink(missing_ok=True)
                status = getattr(exc, "code", None)
                retry_after = retry_after_seconds(getattr(exc, "headers", {}).get("Retry-After") if getattr(exc, "headers", None) else None)
                if status in (429, 503):
                    raise RuntimeError(f"Public Neon endpoint is also throttling {key} (HTTP {status}); stopping without further GETs") from exc
                if attempt == 0:
                    pause(attempt, retry_after)
        if last_error is not None:
            raise RuntimeError(f"Could not download and verify {key}: {type(last_error).__name__}: {last_error}") from last_error

def extract_all():
    for mid, archive in SOURCES.items():
        dest = ROOT / "extract" / mid
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(ROOT / "source" / archive) as z:
            for info in z.infolist():
                target = (dest / info.filename).resolve()
                if not str(target).startswith(str(dest.resolve()) + os.sep):
                    raise RuntimeError(f"Unsafe archive path in {archive}: {info.filename}")
            z.extractall(dest)
        print(f"Extracted {mid}")

def audit():
    report = {"maps": []}
    for mid in SOURCES:
        folder = ROOT / "extract" / mid
        files = [p for p in folder.rglob("*") if p.is_file()]
        glbs = [p for p in files if p.suffix.lower() in (".glb", ".gltf")]
        voxs = [p for p in files if p.suffix.lower() == ".vox"]
        xmls = [p for p in files if p.suffix.lower() == ".xml"]
        item = {"id": mid, "title": TITLES[mid], "archive_bytes": (ROOT/"source"/SOURCES[mid]).stat().st_size,
                "file_count": len(files), "glb": [str(p.relative_to(folder)) for p in glbs],
                "vox_count": len(voxs), "xml_count": len(xmls), "models": []}
        for p in glbs:
            scene = trimesh.load(str(p), force="scene", process=False)
            meshes = list(scene.geometry.values()) if isinstance(scene, trimesh.Scene) else [scene]
            tri = sum(len(m.faces) for m in meshes if hasattr(m, "faces"))
            bounds = scene.bounds.tolist() if hasattr(scene, "bounds") and scene.bounds is not None else None
            item["models"].append({"file": str(p.relative_to(folder)), "triangles": tri, "bounds": bounds})
        for x in xmls:
            try:
                root = etree.parse(str(x))
                item.setdefault("xml", []).append({"file": str(x.relative_to(folder)), "root": root.getroot().tag,
                    "elements": len(root.getroot().xpath("//*"))})
            except Exception as exc:
                item.setdefault("xml_errors", []).append({"file": str(x.relative_to(folder)), "error": str(exc)})
        report["maps"].append(item)
    ROOT.mkdir(exist_ok=True)
    (ROOT/"report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))

def load_scene(path: Path):
    scene = trimesh.load(str(path), force="scene", process=False)
    if isinstance(scene, trimesh.Trimesh):
        scene = trimesh.Scene(scene)
    if not scene.geometry:
        raise RuntimeError(f"No geometry in {path}")
    # Preserve the GLB node graph. Map-specific axis and unit conversion is a separate verified step.
    return scene

def decimate(mesh: trimesh.Trimesh, target: int):
    if len(mesh.faces) <= target:
        return mesh.copy()
    try:
        out = mesh.simplify_quadric_decimation(face_count=target)
    except Exception as exc:
        raise RuntimeError("LOD decimation unavailable; fast-simplification dependency failed") from exc
    if len(out.faces) > target:
        raise RuntimeError(f"Decimator exceeded face budget: {len(out.faces)} > {target}")
    return out

def vox_asset_to_glb(path: Path, output: Path):
    """Export a local-geometry probe only; never represent it as an assembled playable map."""
    models = vox_models_to_scenes(path.read_bytes(), path.name)
    probe = trimesh.Scene()
    model_rows = []
    total_triangles = 0
    for model_index, row in enumerate(models):
        model_scene = row["scene"]
        for geometry_index, (geometry_name, geometry) in enumerate(model_scene.geometry.items()):
            if not isinstance(geometry, trimesh.Trimesh):
                continue
            mesh = geometry.copy()
            node = f"model_{model_index}_{geometry_index}_{geometry_name}"
            probe.add_geometry(mesh, geom_name=node, node_name=node)
            total_triangles += len(mesh.faces)
        model_rows.append({
            "model_id": row["model_id"],
            "object_name": row["object_name"],
            "metadata": row["metadata"],
            "transform_chain_raw": row["transform_chain_raw"],
            "world_transform_approved": False,
        })
    if not probe.geometry:
        raise RuntimeError(f"No triangle geometry produced from VOX: {path}")
    probe.metadata.update({
        "probe_only": True,
        "source_vox": path.name,
        "coordinate_policy": "raw voxel axes and units; Teardown world transform not applied",
        "world_transform_approved": False,
        "triangles": total_triangles,
    })
    output.parent.mkdir(parents=True, exist_ok=True)
    glb = probe.export(file_type="glb")
    if not isinstance(glb, (bytes, bytearray)) or not glb.startswith(b"glTF"):
        raise RuntimeError(f"VOX probe did not export a valid GLB: {path}")
    output.write_bytes(glb)
    report = {
        "probe_only": True,
        "source_vox": path.name,
        "glb": output.name,
        "triangles": total_triangles,
        "models": model_rows,
        "world_transform_approved": False,
        "limitations": [
            "This is local VOX geometry, not a complete map scene.",
            "Teardown XML placement, VOX axes, physical scale, pivots, rotation order and hierarchy composition are not applied.",
            "Do not publish this probe as a playable map or use its bounds/spawn as world coordinates."
        ],
    }
    output.with_name("probe.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"LOCAL VOX PROBE ONLY: {output} triangles={total_triangles}; world transforms not applied")
    return report

def build_scene_inventory(folder: Path, output: Path, entrypoint_name: str):
    """Inventory every XML scene/prefab, preserving raw transforms and explicit parse failures."""
    xml_files = sorted(p for p in folder.rglob("*.xml") if p.is_file())
    if not xml_files:
        raise RuntimeError(f"No XML scene files found under {folder}")
    rows = []
    failures = []
    node_count = 0
    for path in xml_files:
        try:
            item = inspect_xml(path, folder)
            rows.append(item)
            node_count += len(item["geometry_and_spawn_nodes"])
        except Exception as exc:
            head = path.read_bytes()[:32]
            kind = "rtf_mislabeled_as_xml" if head.lstrip().startswith(b"{\\rtf") else "xml_parse_error"
            failures.append({
                "source_file": path.relative_to(folder).as_posix(),
                "classification": kind,
                "error_type": type(exc).__name__,
                "error": str(exc)[:500],
                "first_32_bytes_hex": head.hex(),
            })
    report = {
        "schema_version": 1,
        "map_source": folder.name,
        "xml_files_found": len(xml_files),
        "xml_files_parsed": len(rows),
        "xml_parse_failures": failures,
        "geometry_and_spawn_node_count": node_count,
        "world_transforms_approved": False,
        "sources": rows,
        "policy": "Raw source transforms only. No composed world transforms, axis conversion, unit conversion, pivot handling, or spawn approval.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    entrypoints = [p for p in xml_files if p.name == entrypoint_name]
    if len(entrypoints) != 1:
        raise RuntimeError(f"{folder.name}: expected exactly one {entrypoint_name}, found {len(entrypoints)}")
    graph = resolve_xml_graph(folder, entrypoints[0].relative_to(folder).as_posix())
    graph_path = output.with_name("xml_dependency_graph.json")
    graph_path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"XML scene inventory: {report['xml_files_parsed']}/{len(xml_files)} parsed, {node_count} nodes, {len(failures)} parse failures")
    print(f"XML dependency graph: entry={graph['entrypoint']}, reachable={graph['reachable_xml_count']}, refs={graph['dependency_reference_count']}, cycles={len(graph['cycles'])}")
    return report

def convert():
    extract_all()
    audit()
    outroot = ROOT / "output"
    for mid in SOURCES:
        folder = ROOT / "extract" / mid
        out = outroot / mid
        out.mkdir(parents=True, exist_ok=True)
        vox = sorted(folder.rglob("*.vox"))
        xml = list(folder.rglob("*.xml"))
        if not vox or not xml:
            raise RuntimeError(f"{mid}: expected both VOX models and XML scene definition")
        # Record all scene/prefab XML resources; raw transforms are preserved but never composed.
        build_scene_inventory(folder, out / "scene_inventory.json", SCENE_ENTRYPOINTS[mid])
        dependency_graph_path = out / "xml_dependency_graph.json"
        dependency_graph = json.loads(dependency_graph_path.read_text(encoding="utf-8"))
        vox_inventory = inventory_vox_resources(folder, dependency_graph)
        (out / "vox_resource_inventory.json").write_text(
            json.dumps(vox_inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Reachable VOX resources: {vox_inventory['unique_vox_resource_count']} unique, "
              f"{vox_inventory['parsed_vox_resource_count']} parsed, "
              f"{vox_inventory['unresolved_vox_reference_count']} unresolved references")
        # A single local-geometry probe is diagnostic only, not a complete map.
        vox_asset_to_glb(vox[0], out / "probe.glb")

def sha(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def upload():
    # Upload is intentionally gated on all maps having four verified outputs and a valid manifest.
    client = s3("write")
    manifests = list((ROOT/"output").glob("*/manifest.json"))
    if len(manifests) != len(SOURCES):
        raise RuntimeError(f"Refusing upload: expected {len(SOURCES)} validated manifests for configured maps, found {len(manifests)}")
    for manifest in manifests:
        data = json.loads(manifest.read_text())
        if set(data.get("files", {})) != {"high", "medium", "low", "collision"} or not data.get("spawn"):
            raise RuntimeError(f"Refusing unverified manifest: {manifest}")
    for manifest in manifests:
        mid = manifest.parent.name
        for path in manifest.parent.iterdir():
            if path.is_file():
                key = f"maps/{mid}/{path.name}"
                client.upload_file(str(path), os.environ["NEON_BUCKET"], key,
                    ExtraArgs={"ContentType": "model/gltf-binary" if path.suffix == ".glb" else "application/json"})
                print(f"Uploaded maps/{mid}/{path.name}")

def verify():
    report = json.loads((ROOT/"report.json").read_text())
    for item in report.get("maps", []):
        mid = item["id"]
        manifest_path = ROOT/"output"/mid/"manifest.json"
        if not manifest_path.exists():
            raise RuntimeError(f"Missing manifest for {mid}; nothing has been published")
        manifest = json.loads(manifest_path.read_text())
        for entry in manifest["files"].values():
            url = entry["url"]
            req = Request(url, method="HEAD")
            with urlopen(req, timeout=60) as res:
                if res.status != 200:
                    raise RuntimeError(f"HTTP {res.status}: {url}")
                length = int(res.headers.get("Content-Length", "-1"))
                if length != entry["size"]:
                    raise RuntimeError(f"Content-Length mismatch: {url}")
            with urlopen(Request(url), timeout=120) as res:
                payload = res.read()
            if len(payload) != entry["size"] or hashlib.sha256(payload).hexdigest() != entry["sha256"]:
                raise RuntimeError(f"Downloaded content hash/size mismatch: {url}")
            print(f"VERIFIED HTTP 200 size={length} sha256={entry['sha256']} {url}")

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"download","convert","upload","verify"}:
        raise SystemExit("Usage: map_pipeline.py download|convert|upload|verify")
    try:
        globals()[sys.argv[1]]()
    except Exception as exc:
        print(f"::error::{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
