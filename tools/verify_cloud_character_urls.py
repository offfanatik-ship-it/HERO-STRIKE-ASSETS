#!/usr/bin/env python3
"""Download every published character tier and verify its cloud URL and checksum."""
import hashlib
import json
import urllib.request
from pathlib import Path

manifest_path = Path("cloud/characters/manifest.json")
if not manifest_path.is_file():
    raise SystemExit("Cloud character manifest is missing")
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
verified = 0
for character in manifest.get("characters", []):
    if not isinstance(character, dict) or not isinstance(character.get("base"), dict):
        continue
    tiers = {"low": character["base"]}
    tiers.update(character.get("hd", {}))
    for tier, item in tiers.items():
        url = str(item.get("url", ""))
        expected_hash = str(item.get("sha256", "")).lower()
        expected_size = int(item.get("bytes", 0))
        if not url.startswith("https://media.githubusercontent.com/media/"):
            raise SystemExit(f"{character.get('id')}/{tier}: URL is not the Git LFS media endpoint")
        digest = hashlib.sha256()
        size = 0
        signature = b""
        request = urllib.request.Request(url, headers={"User-Agent": "HERO-STRIKE-cloud-audit/1.0"})
        with urllib.request.urlopen(request, timeout=180) as response:
            if response.status != 200:
                raise SystemExit(f"{character.get('id')}/{tier}: HTTP {response.status}")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                if size < 4:
                    signature += chunk[:4 - size]
                size += len(chunk)
                digest.update(chunk)
        actual_hash = digest.hexdigest()
        if size != expected_size or actual_hash != expected_hash or signature != b"glTF":
            raise SystemExit(
                f"{character.get('id')}/{tier}: verification failed "
                f"(size {size}/{expected_size}, sha256 {actual_hash}/{expected_hash})"
            )
        verified += 1
        print(f"VERIFIED_CLOUD_MODEL {character['id']}/{tier} bytes={size} sha256={actual_hash}")
print(f"CLOUD_CHARACTER_URLS_OK {verified}")
if verified != int(manifest.get("available_character_count", 0)) * 3:
    raise SystemExit("Cloud verification count does not match available character count")
