#!/usr/bin/env python3
"""Prepare LOW/MEDIUM/ULTRA GLB variants for the approved HERO STRIKE roster in CI.

All conversion and optimization runs in GitHub Actions cloud infrastructure,
never inside the APK or on Android.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

ROSTER = {
    "saitama": ("Saitama", ("saitama",)),
    "yuji-itadori": ("Yuji Itadori", ("yuji_itadori", "yuji itadori", "yuji")),
    "meliodas": ("Meliodas", ("meliodas",)),
    "gabimaru": ("Gabimaru", ("gabimaru",)),
    "ichigo": ("Ichigo Kurosaki", ("ichigo",)),
    "albedo": ("Albedo", ("albedo",)),
    "naruto": ("Naruto Uzumaki", ("naruto", "uzumaki")),
    "sung-jin-woo": ("Sung Jin-Woo", ("sung-jin-woo", "sung jin woo", "arise_solo_leveling", "solo_leveling")),
}
MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
MAX_EXPANDED_BYTES = 2 * 1024 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 30000
SUPPORTED_SOURCE_FORMATS = {".glb", ".gltf", ".fbx", ".dae", ".obj", ".blend"}
SOURCE_PRIORITY = {".glb": 6, ".gltf": 5, ".fbx": 4, ".dae": 3, ".obj": 2, ".blend": 1}


def run(command: list[str]) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, check=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_glb(path: Path) -> None:
    if not path.is_file() or path.stat().st_size <= 4:
        raise RuntimeError(f"Missing or empty GLB: {path}")
    with path.open("rb") as stream:
        if stream.read(4) != b"glTF":
            raise RuntimeError(f"Invalid GLB header: {path}")


def safe_extract_zip(archive: Path, destination: Path) -> int:
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        raise RuntimeError(f"Archive exceeds size limit: {archive}")
    destination.mkdir(parents=True, exist_ok=True)
    expanded = 0
    with zipfile.ZipFile(archive) as source:
        if len(source.infolist()) > MAX_ARCHIVE_ENTRIES:
            raise RuntimeError(f"Archive contains too many entries: {archive}")
        bad = source.testzip()
        if bad:
            raise RuntimeError(f"ZIP CRC error in {archive}: {bad}")
        for item in source.infolist():
            name = item.filename.replace("\\", "/")
            if name in ("/", "./", ""):
                continue
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise RuntimeError(f"Unsafe ZIP path in {archive}: {name!r}")
            mode = (item.external_attr >> 16) & 0o170000
            if mode not in (0, 0o100000, 0o040000):
                raise RuntimeError(f"Non-regular ZIP entry in {archive}: {name}")
            target = destination.joinpath(*relative.parts)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            expanded += item.file_size
            if expanded > MAX_EXPANDED_BYTES:
                raise RuntimeError(f"Expanded archive exceeds size limit: {archive}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open(item) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst, length=8 * 1024 * 1024)
    return expanded


def unpack_roster_archives(source_root: Path) -> None:
    # Only Albedo and Naruto archives belong to the approved roster. Shadow is excluded.
    wanted = ("albedo", "naruto", "uzumaki")
    archives = sorted(p for p in source_root.rglob("*.zip") if any(token in str(p).lower() for token in wanted))
    for archive in archives:
        destination = archive.parent / (archive.stem + "_extracted")
        if destination.exists():
            shutil.rmtree(destination)
        size = safe_extract_zip(archive, destination)
        print(f"ARCHIVE_OK {archive.name} expanded={size} destination={destination}", flush=True)
    for item in sorted(p for p in source_root.rglob("*") if p.is_file() and any(token in str(p).lower() for token in wanted)):
        print(f"ROSTER_ARCHIVE_FILE {item.relative_to(source_root)} bytes={item.stat().st_size}", flush=True)


def resolve_sources(source_root: Path) -> dict[str, Path]:
    all_sources = sorted(
        p for p in source_root.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED_SOURCE_FORMATS
    )
    if not all_sources:
        raise RuntimeError(f"No supported 3D source files found under {source_root}")
    resolved: dict[str, Path] = {}
    for character_id, (_title, aliases) in ROSTER.items():
        candidates = [
            p for p in all_sources
            if any(alias in str(p.relative_to(source_root)).lower() for alias in aliases)
        ]
        if not candidates:
            inventory = "\n".join(
                f"{p.relative_to(source_root)} ({p.suffix.lower()}, {p.stat().st_size} bytes)"
                for p in all_sources
            )
            raise RuntimeError(
                f"No supported 3D source found for {character_id}. Available source inventory:\n{inventory}"
            )
        candidates.sort(
            key=lambda p: (SOURCE_PRIORITY.get(p.suffix.lower(), 0), p.stat().st_size, str(p)),
            reverse=True,
        )
        resolved[character_id] = candidates[0]
        print(
            f"SOURCE_SELECTED {character_id}: {candidates[0].relative_to(source_root)} "
            f"({candidates[0].suffix.lower()}, {candidates[0].stat().st_size} bytes)",
            flush=True,
        )
    if len(set(resolved.values())) != len(ROSTER):
        raise RuntimeError("Two roster IDs resolved to the same source file.")
    return resolved


def prepare_glb(source: Path, destination: Path, blender_script: Path) -> Path:
    if source.suffix.lower() == ".glb":
        validate_glb(source)
        return source
    destination.parent.mkdir(parents=True, exist_ok=True)
    suffix = source.suffix.lower()
    if suffix == ".gltf":
        run(["gltf-transform", "copy", str(source), str(destination)])
    elif suffix == ".blend":
        run(["blender", "--background", str(source), "--python", str(blender_script), "--", "--output", str(destination)])
    elif suffix in {".fbx", ".obj", ".dae"}:
        run(["blender", "--background", "--python", str(blender_script), "--", "--input", str(source), "--output", str(destination)])
    else:
        raise RuntimeError(f"Unsupported character source format: {source.suffix}")
    validate_glb(destination)
    return destination


def make_variant(source: Path, destination: Path, quality: str) -> bool:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    optimized = False
    if quality in ("low", "medium"):
        ratio, texture_size = (("0.32", "768") if quality == "low" else ("0.72", "2048"))
        simplified = destination.with_name(destination.stem + ".simplified.glb")
        resized = destination.with_name(destination.stem + ".resized.glb")
        run(["gltf-transform", "simplify", str(destination), str(simplified), "--ratio", ratio, "--error", "0.001"])
        run(["gltf-transform", "resize", str(simplified), str(resized), "--width", texture_size, "--height", texture_size])
        if resized.stat().st_size < source.stat().st_size:
            resized.replace(destination)
            optimized = True
        else:
            resized.unlink(missing_ok=True)
            shutil.copy2(source, destination)
        simplified.unlink(missing_ok=True)
    validate_glb(destination)
    return optimized


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    source_root = args.source_root.resolve()
    output = args.output_dir.resolve()
    if not source_root.is_dir():
        raise SystemExit(f"Source directory does not exist: {source_root}")
    if output.exists():
        shutil.rmtree(output)
    for quality in ("low", "medium", "ultra"):
        (output / quality).mkdir(parents=True, exist_ok=True)
    unpack_roster_archives(source_root)
    sources = resolve_sources(source_root)
    blender_script = Path(__file__).with_name("export_character_glb.py").resolve()
    if not blender_script.is_file():
        raise RuntimeError(f"Blender export helper is missing: {blender_script}")
    report: dict[str, object] = {"schema_version": 1, "roster": {}}
    package_characters: dict[str, dict[str, str]] = {}
    for character_id, (title, _aliases) in ROSTER.items():
        source = sources[character_id]
        prepared_source = prepare_glb(source, output / "sources" / f"{character_id}.glb", blender_script)
        entry: dict[str, object] = {
            "title": title,
            "source": str(source.relative_to(source_root)),
            "source_format": source.suffix.lower(),
            "source_size": source.stat().st_size,
            "source_sha256": sha256(source),
            "prepared_glb": str(prepared_source.relative_to(output)) if prepared_source.is_relative_to(output) else "original-glb",
            "variants": {},
        }
        for quality in ("low", "medium", "ultra"):
            target = output / quality / f"{character_id}-{quality}.glb"
            optimized = make_variant(prepared_source, target, quality)
            entry["variants"][quality] = {
                "file": str(target.relative_to(output)),
                "size": target.stat().st_size,
                "sha256": sha256(target),
                "optimized": optimized,
            }
        report["roster"][character_id] = entry
        package_characters[character_id] = {
            "medium": f"characters/{character_id}-medium.glb",
            "ultra": f"characters/{character_id}-ultra.glb",
        }
    package = {
        "schema_version": 2,
        "medium_pck": "medium.pck",
        "ultra_pck": "ultra.pck",
        "characters": package_characters,
    }
    (output / "quality_pack.json").write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "roster-build-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
