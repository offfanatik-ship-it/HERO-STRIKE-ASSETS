#!/usr/bin/env python3
"""Verify Android package contains the cloud loader but no character source/import assets."""
from pathlib import Path
import sys
import zipfile

apk = Path(sys.argv[1] if len(sys.argv) > 1 else "GodotProject/build/HeroStrike-debug.apk")
if not apk.is_file() or apk.stat().st_size == 0:
    raise SystemExit(f"APK missing or empty: {apk}")

character_ids = ("saitama", "yuji", "meliodas", "gabimaru", "ichigo", "albedo", "naruto")
with zipfile.ZipFile(apk) as archive:
    lower_names = [name.lower() for name in archive.namelist()]
    if not any("charactercloud.gdc" in name for name in lower_names):
        raise SystemExit("APK does not contain the CharacterCloud loader")

    leaked = [
        name for name in lower_names
        if (
            "/assets/characters/" in name
            or any(character in name for character in character_ids)
            and name.endswith((".glb", ".gltf", ".scn", ".ctex", ".png", ".jpg", ".jpeg", ".webp"))
            or "/.godot/imported/" in name and any(character in name for character in character_ids)
        )
    ]
    if leaked:
        raise SystemExit("Character model/texture resources were embedded in APK:\n" + "\n".join(leaked[:100]))

print(f"APK_CLOUD_CHARACTERS_ONLY_OK size_bytes={apk.stat().st_size}")
print("CharacterCloud loader is packaged; no character source, model, or texture assets are embedded.")
