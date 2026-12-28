#!/usr/bin/env python3
"""Prepare LOW/MEDIUM/ULTRA GLB variants for the approved HERO STRIKE roster in CI.

This runs in GitHub Actions cloud infrastructure, never inside the APK or on Android.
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
    # Only Albedo and Naruto archives belong to the approved roster.
    # Shadow is intentionally excluded.
    wanted = ("albedo", "naruto", "uzumaki")
    processed: set[Path] = set()
    for _depth in range(3):
        archives = sorted(
            p for p in source_root.rglob("*.zip")
            if p not in processed and any(token in str(p).lower() for token in wanted)
        )
        if not archives:
            break
        for archive in archives:
            processed.add(archive)
            destination = archive.parent / (archive.stem + "_extracted")
            if destination.exists():
                shutil.rmtree(destination)
            size = safe_extract_zip(archive, destination)
            print(f"ARCHIVE_OK {archive.name} expanded={size} destination={destination}", flush=True)


def resolve_sources(source_root: Path) -> dict[str, Path]:
    all_glbs = sorted(p for p in source_root.rglob("*.glb") if p.is_file())
    if not all_glbs:
        raise RuntimeError(f"No GLB sources found under {source_root}")
    resolved: dict[str, Path] = {}
    for character_id, (_title, aliases) in ROSTER.items():
        candidates = [
            p for p in all_glbs
            if any(alias in str(p.relative_to(source_root)).lower() for alias in aliases)
        ]
        if not candidates:
            inventory = "\n".join(str(p.relative_to(source_root)) for p in all_glbs)
            raise RuntimeError(
                f"No GLB found for {character_id}. Available GLB inventory:\n{inventory}"
            )
        candidates.sort(key=lambda p: (p.stat().st_size, str(p)), reverse=True)
        resolved[character_id] = candidates[0]
        if len(candidates) > 1:
            print(
                f"SOURCE_MATCH {character_id}: selected largest {candidates[0]} from "
                f"{[str(p) for p in candidates]}",
                flush=True,
            )
        validate_glb(candidates[0])
    if len(set(resolved.values())) != len(ROSTER):
        raise RuntimeError("Two roster IDs resolved to the same GLB source file.")
    return resolved


def make_variant(source: Path, destination: Path, quality: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    if quality in ("low", "medium"):
        ratio, texture_size = (("0.32", "768") if quality == "low" else ("0.72", "2048"))
        simplified = destination.with_name(destination.stem + ".simplified.glb")
        resized = destination.with_name(destination.stem + ".resized.glb")
        run(["gltf-transform", "simplify", str(destination), str(simplified), "--ratio", ratio, "--error", "0.001"])
        run(["gltf-transform", "resize", str(simplified), str(resized), "--width", texture_size, "--height", texture_size])
        resized.replace(destination)
        simplified.unlink(missing_ok=True)
    validate_glb(destination)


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
    report: dict[str, object] = {"schema_version": 1, "roster": {}}
    package_characters: dict[str, dict[str, str]] = {}
    for character_id, (title, _aliases) in ROSTER.items():
        source = sources[character_id]
        entry: dict[str, object] = {
            "title": title,
            "source": str(source.relative_to(source_root)),
            "source_size": source.stat().st_size,
            "source_sha256": sha256(source),
            "variants": {},
        }
        for quality in ("low", "medium", "ultra"):
            target = output / quality / f"{character_id}-{quality}.glb"
            make_variant(source, target, quality)
            entry["variants"][quality] = {
                "file": str(target.relative_to(output)),
                "size": target.stat().st_size,
                "sha256": sha256(target),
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
    (output / "quality_pack.json").write_text(
        json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "roster-build-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
