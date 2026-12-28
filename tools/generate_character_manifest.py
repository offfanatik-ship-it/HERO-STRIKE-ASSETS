#!/usr/bin/env python3
"""Generate the public cloud manifest for required base and optional HD character models."""
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ROOT / "GodotProject/Assets/Characters/Variants"
OUT = ROOT / "cloud/characters/manifest.json"
REPO = "offfanatik-ship-it/HERO-STRIKE-ASSETS"
BRANCH = "main"
CHARACTERS = [
    ("saitama", "Сайтама", "Saitama"),
    ("yuji", "Юдзи", "Yuji"),
    ("meliodas", "Мелиодас", "Meliodas"),
    ("gabimaru", "Габимару", "Gabimaru"),
    ("ichigo", "Ичиго", "Ichigo"),
    ("albedo", "Альбедо", "Albedo"),
    ("naruto", "Наруто", "Naruto"),
]
MISSING = [
    {"id": "shadow", "name": "Шэдоу", "available": False, "reason": "Source archive contains only .pth and .index files; no 3D model."},
    {"id": "rimuru", "name": "Римуру", "available": False, "reason": "The requested Unity package was not supplied; no Godot-convertible source is available."},
]
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()
models=[]
for ident,name,_ in CHARACTERS:
    variants={}
    for tier in ("low","medium","ultra"):
        path=VARIANTS/ident/f"{tier}.glb"
        if not path.is_file():
            raise SystemExit(f"Missing variant: {path}")
        rel=path.relative_to(ROOT).as_posix()
        variants[tier]={
            "url":f"https://media.githubusercontent.com/media/{REPO}/{BRANCH}/{rel}",
            "sha256":sha(path),
            "bytes":path.stat().st_size,
        }
    models.append({
        "id":ident,"name":name,"required":True,
        "base":{"quality":"low",**variants["low"]},
        "hd":{"medium":variants["medium"],"ultra":variants["ultra"]},
    })
data={
    "schema_version":1,
    "game":"HERO STRIKE 5V5",
    "branch":BRANCH,
    "required_character_count":9,
    "available_character_count":len(models),
    "characters":models+MISSING,
    "hd_package":{
        "id":"characters-hd",
        "name":"HD-модели персонажей",
        "optional":True,
        "contains":["medium","ultra"],
        "models":[x["id"] for x in models],
    },
}
OUT.parent.mkdir(parents=True,exist_ok=True)
OUT.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(data,ensure_ascii=False,indent=2))
