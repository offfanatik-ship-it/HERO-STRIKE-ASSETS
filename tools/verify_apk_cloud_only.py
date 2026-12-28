#!/usr/bin/env python3
"""Verify the Android package contains the cloud loader but no embedded character models."""
from pathlib import Path
import sys
import zipfile

apk = Path(sys.argv[1] if len(sys.argv) > 1 else "GodotProject/build/HeroStrike-debug.apk")
if not apk.is_file() or apk.stat().st_size == 0:
    raise SystemExit(f"APK missing or empty: {apk}")

character_ids = ("saitama", "yuji", "meliodas", "gabimaru", "ichigo", "albedo", "naruto")
with zipfile.ZipFile(apk) as archive:
    names = archive.namelist()
    lower_names = [name.lower() for name in names]
    if not any("charactercloud.gdc" in name for name in lower_names):
        raise SystemExit("APK does not contain the CharacterCloud loader")
    leaked = [
        name for name in lower_names
        if any(character in name for character in character_ids)
        and (name.endswith((".glb", ".gltf", ".scn", ".ctex")) or "/.godot/imported/" in name)
    ]
    if leaked:
        raise SystemExit("Character model resources were embedded in APK:\n" + "\n".join(leaked[:50]))
    if any("/assets/characters/variants/" in name for name in lower_names):
        raise SystemExit("Character variant source folder was packaged into APK")
print(f"APK_CLOUD_CHARACTERS_ONLY_OK size_bytes={apk.stat().st_size}")
print("CharacterCloud loader is packaged; no character GLB/SCN/texture assets are embedded.")
