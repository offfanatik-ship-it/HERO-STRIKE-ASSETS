#!/usr/bin/env python3
"""Build LOW base PCK plus optional MEDIUM/ULTRA PCKs from one Godot source project."""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}

def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)

def optimize_project(source: Path, work: Path, quality: str, godot: str) -> tuple[Path, dict]:
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(source, work, ignore=shutil.ignore_patterns(".godot", ".git", "*.tmp", "*.import"))
    ratios = {"LOW": 0.32, "MEDIUM": 0.72}
    max_texture = {"LOW": 768, "MEDIUM": 2048}
    glbs = sorted(p for p in work.rglob("*.glb") if ".godot" not in p.parts)
    images = sorted(p for p in work.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS and ".godot" not in p.parts)
    changed_glbs = 0
    if quality in ratios:
        for index, glb in enumerate(glbs, 1):
            tmp = glb.with_name(glb.stem + ".optimized.glb")
            run(["gltf-transform", "simplify", str(glb), str(tmp), "--ratio", str(ratios[quality]), "--error", "0.001"])
            resized = glb.with_name(glb.stem + ".resized.glb")
            run(["gltf-transform", "texture-resize", str(tmp), str(resized), "--width", str(max_texture[quality]), "--height", str(max_texture[quality])])
            os.replace(resized, glb)
            tmp.unlink(missing_ok=True)
            changed_glbs += 1
            print(f"{quality}: processed GLB {index}/{len(glbs)}: {glb.name}", flush=True)
        try:
            from PIL import Image
        except ImportError as exc:
            raise RuntimeError("Pillow is required to resize loose image textures") from exc
        changed_images = 0
        for image_path in images:
            with Image.open(image_path) as image:
                if max(image.size) <= max_texture[quality]:
                    continue
                image.thumbnail((max_texture[quality], max_texture[quality]), Image.Resampling.LANCZOS)
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA" if "transparency" in image.info else "RGB")
                save_args = {"quality": 88, "optimize": True} if image_path.suffix.lower() in {".jpg", ".jpeg"} else {"optimize": True}
                image.save(image_path, **save_args)
                changed_images += 1
        print(f"{quality}: simplified_glb={changed_glbs}, resized_loose_textures={changed_images}", flush=True)
    run([godot, "--headless", "--path", str(work), "--editor", "--quit"])
    preset_file = work / "export_presets.cfg"
    preset_file.write_text("""[preset.0]
name="Linux/X11"
platform="Linux"
runnable=true
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""
encryption_include_filters=""
encryption_exclude_filters=""
encrypt_pck=false
encrypt_directory=false

[preset.0.options]
custom_template/debug=""
custom_template/release=""
debug/export_console_wrapper=1
binary_format/64_bits=true
binary_format/embed_pck=false
texture_format/bptc=false
texture_format/s3tc=false
texture_format/etc=false
texture_format/etc2=true
""", encoding="utf-8")
    return work, {"quality": quality, "source_glb_count": len(glbs), "processed_glb_count": changed_glbs if quality in ratios else 0, "source_loose_texture_count": len(images)}

def build_character_variants(source: Path, output: Path) -> dict:
    report = {}
    for quality, filename in [("LOW", "Sung-Jin-Woo-Low.glb"), ("MEDIUM", "Sung-Jin-Woo-Medium.glb"), ("ULTRA", "Sung-Jin-Woo-Ultra.glb")]:
        target = output / filename
        shutil.copy2(source, target)
        if quality in ("LOW", "MEDIUM"):
            ratio = "0.32" if quality == "LOW" else "0.72"
            texture_size = "768" if quality == "LOW" else "2048"
            simplified = target.with_suffix(".simplified.glb")
            resized = target.with_suffix(".resized.glb")
            run(["gltf-transform", "simplify", str(target), str(simplified), "--ratio", ratio, "--error", "0.001"])
            run(["gltf-transform", "texture-resize", str(simplified), str(resized), "--width", texture_size, "--height", texture_size])
            os.replace(resized, target)
            simplified.unlink(missing_ok=True)
        with target.open("rb") as stream:
            if stream.read(4) != b"glTF":
                raise RuntimeError(f"{quality} character GLB has invalid magic header")
        report[quality.lower()] = {"file": filename, "bytes": target.stat().st_size}
    return report

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--character", required=True, type=Path)
    parser.add_argument("--godot", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = args.project.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {"character": build_character_variants(args.character.resolve(), out)}
    for quality, filename in [("LOW", "Morthea-Low.pck"), ("MEDIUM", "Morthea-Medium.pck"), ("ULTRA", "Morthea-Ultra.pck")]:
        work = out / ("project-" + quality.lower())
        optimize_project(source, work, quality, args.godot)
        target = out / filename
        run([args.godot, "--headless", "--path", str(work), "--export-pack", "Linux/X11", str(target)])
        if not target.is_file() or target.stat().st_size < 1024:
            raise RuntimeError(f"{quality} PCK was not produced correctly")
        report[quality.lower()] = {"file": filename, "bytes": target.stat().st_size}
        shutil.rmtree(work)
    (out / "quality-build-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
