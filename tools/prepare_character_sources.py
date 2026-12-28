#!/usr/bin/env python3
"""Safely extract only game-relevant source files from character archives."""
from pathlib import Path
import json, zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "SourceAssets/CharacterArchives"
STAGING = ROOT / "build/character-source"
REPORT = ROOT / "character-source-extraction.json"
SPECS = [
    ("albedo - overlord.zip", "Albedo"),
    ("uzumaki naruto.zip", "Naruto"),
]
allowed = {".fbx", ".obj", ".mtl", ".png", ".jpg", ".jpeg", ".tga", ".webp", ".bmp"}
result = {"extracted": [], "skipped": [], "errors": []}
for archive_name, character in SPECS:
    source = ARCHIVES / archive_name
    if not source.is_file():
        result["errors"].append(f"Missing archive: {archive_name}")
        continue
    target = STAGING / character
    target.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(source) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                suffix = Path(info.filename).suffix.lower()
                if suffix not in allowed:
                    result["skipped"].append({"character": character, "file": info.filename, "reason": "unsupported source format"})
                    continue
                # Never trust archive paths; keep only the original basename.
                name = Path(info.filename.replace("\\", "/")).name
                if not name or name in {".", ".."}:
                    continue
                destination = target / name
                with archive.open(info) as src, destination.open("wb") as dst:
                    dst.write(src.read())
                result["extracted"].append({"character": character, "file": name, "bytes": destination.stat().st_size})
    except (zipfile.BadZipFile, OSError) as exc:
        result["errors"].append(f"{archive_name}: {exc}")
REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
if result["errors"]:
    raise SystemExit(1)
for character in ("Albedo", "Naruto"):
    folder = STAGING / character
    if not list(folder.glob("*.fbx")):
        raise SystemExit(f"No FBX model found for {character}")
