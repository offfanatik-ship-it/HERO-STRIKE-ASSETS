#!/usr/bin/env python3
"""Audit character source assets after a real Git LFS checkout."""
from __future__ import annotations
import hashlib, json, struct, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GLB_DIR = ROOT / "GodotProject/Assets/Characters/Incoming"
ARCHIVE_DIR = ROOT / "SourceAssets/CharacterArchives"
REPORT = ROOT / "character-assets-audit.json"
GLBS = [
    "saitama_one_punch_man_-_revised.glb",
    "yuji_itadori.glb",
    "seven_deadly_sins_meliodas_rig.glb",
    "gabimaru_3d.glb",
    "ichigo_kurosaki.glb",
]
ZIPS = ["Kagenou-Shadow_Mode.zip", "albedo - overlord.zip", "uzumaki naruto.zip"]
results = {"glb": [], "archives": [], "missing": [], "unitypackage": "not supplied"}
errors = []

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

for name in GLBS:
    p = GLB_DIR / name
    if not p.is_file():
        results["missing"].append(str(p.relative_to(ROOT))); errors.append(f"Missing GLB: {name}"); continue
    size = p.stat().st_size
    with p.open("rb") as f:
        head = f.read(20)
    if head.startswith(b"version https://git-lfs.github.com/spec/v1"):
        errors.append(f"Git LFS pointer was not hydrated: {name}"); continue
    if len(head) < 20 or head[:4] != b"glTF":
        errors.append(f"Invalid GLB header: {name}"); continue
    version, declared = struct.unpack("<II", head[4:12])
    if version != 2 or declared != size:
        errors.append(f"Invalid GLB version/length: {name}"); continue
    results["glb"].append({"file": name, "bytes": size, "sha256": sha256(p), "glb_version": version})

for name in ZIPS:
    p = ARCHIVE_DIR / name
    if not p.is_file():
        results["missing"].append(str(p.relative_to(ROOT))); errors.append(f"Missing ZIP: {name}"); continue
    if p.stat().st_size < 22:
        errors.append(f"Archive too small or LFS pointer: {name}"); continue
    if p.read_bytes()[:64].startswith(b"version https://git-lfs.github.com/spec/v1"):
        errors.append(f"Git LFS pointer was not hydrated: {name}"); continue
    try:
        with zipfile.ZipFile(p) as z:
            infos = [i for i in z.infolist() if not i.is_dir()]
            formats = sorted({Path(i.filename).suffix.lower() for i in infos if Path(i.filename).suffix})
            candidates = [i.filename for i in infos if Path(i.filename).suffix.lower() in {".glb", ".gltf", ".fbx", ".vrm", ".obj", ".pmx", ".blend", ".dae", ".png", ".jpg", ".jpeg", ".tga", ".webp"}]
            results["archives"].append({"file": name, "bytes": p.stat().st_size, "sha256": sha256(p), "entries": len(infos), "formats": formats, "conversion_candidates": candidates[:250]})
    except (zipfile.BadZipFile, OSError) as exc:
        errors.append(f"Cannot read ZIP {name}: {exc}")

unity = ROOT / "SourceAssets/CharacterArchives/rimuru-tempest-outfit-3-whair-mask-3.unitypackage"
if unity.is_file():
    results["unitypackage"] = {"present": True, "bytes": unity.stat().st_size}
else:
    results["unitypackage"] = {"present": False, "note": "The Rimuru Unity package was not present in the supplied Downloads/repository list."}

REPORT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(results, ensure_ascii=False, indent=2))
if errors:
    print("AUDIT_ERRORS:")
    print("\n".join(errors))
    raise SystemExit(1)
print(f"Character source audit passed: {len(results['glb'])} GLB + {len(results['archives'])} ZIP.")
