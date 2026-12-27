#!/usr/bin/env python3
"""Publish a verified runtime ZIP as Pages-safe chunks and update the game catalog."""
from __future__ import annotations
import hashlib
import json
import shutil
from pathlib import Path

SOURCE = Path("/tmp/widestreet-godot-stage2.zip")
DOCS = Path("docs")
MAP_ID = "widestreet-warface-voxel"
CHUNK_SIZE = 40 * 1024 * 1024
BASE_URL = "https://offfanatik-ship-it.github.io/HERO-STRIKE-ASSETS"

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def main() -> None:
    if not SOURCE.is_file():
        raise SystemExit(f"Runtime package is missing: {SOURCE}")
    target = DOCS / "maps" / MAP_ID
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    total_size = SOURCE.stat().st_size
    archive_hash = hashlib.sha256()
    parts = []
    with SOURCE.open("rb") as source:
        index = 0
        while True:
            block = source.read(CHUNK_SIZE)
            if not block:
                break
            archive_hash.update(block)
            name = f"part-{index:03d}.bin"
            (target / name).write_bytes(block)
            parts.append({
                "url": f"{BASE_URL}/maps/{MAP_ID}/{name}",
                "size": len(block),
                "sha256": sha256(block),
            })
            print(f"PUBLISHED_PART={name} bytes={len(block)} sha256={parts[-1]['sha256']}")
            index += 1
    if sum(part["size"] for part in parts) != total_size:
        raise SystemExit("Chunk sizes do not add up to the source archive size.")
    manifest_path = DOCS / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    maps = [item for item in manifest.get("maps", []) if item.get("id") != MAP_ID]
    maps.append({
        "id": MAP_ID,
        "title": "Widestreet — Warface (Godot runtime)",
        "version": "1.0.1",
        "format": "zip",
        "description": "Проверенный runtime-пакет Godot: 207 GLB, 1 200 размещений моделей, voxel-чанки, LOD и 32 CC0-замены внешних объектов.",
        "archive_parts": parts,
        "sha256": archive_hash.hexdigest(),
        "size": total_size,
    })
    manifest["schema_version"] = 1
    manifest["project"] = "HERO STRIKE 5V5"
    manifest["maps"] = maps
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PUBLISHED_ARCHIVE_BYTES={total_size}")
    print(f"PUBLISHED_ARCHIVE_SHA256={archive_hash.hexdigest()}")
    print(f"PUBLISHED_ARCHIVE_PARTS={len(parts)}")
    print("PAGES_MANIFEST_UPDATED=PASS")

if __name__ == "__main__":
    main()
