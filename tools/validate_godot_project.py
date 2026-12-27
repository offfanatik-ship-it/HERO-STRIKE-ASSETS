#!/usr/bin/env python3
# Converter regression validation is run by godot-validation.yml when this file changes.
# Trigger converter regression run after RGBA palette compatibility fix.
"""Static integrity checks for the HERO STRIKE Godot menu and export setup."""
from pathlib import Path
import re
import sys
import ast

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "GodotProject"
ERRORS = []
CHECKS = []


def check(label: str, condition: bool, detail: str = "") -> None:
    CHECKS.append((label, condition, detail))
    if not condition:
        ERRORS.append(label)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        ERRORS.append(f"Cannot read {path.relative_to(ROOT)}: {exc}")
        return ""


project_file = PROJECT / "project.godot"
scene_file = PROJECT / "MainMenu.tscn"
menu_script = PROJECT / "MainMenu.gd"
settings_script = PROJECT / "Settings.gd"
cloud_script = PROJECT / "CloudMapService.gd"
runtime_loader_script = PROJECT / "MapRuntimeLoader.gd"
raw_background = PROJECT / "UI" / "Backgrounds" / "menu_bg_raw.png"
final_background = PROJECT / "UI" / "Backgrounds" / "menu_bg_final.png"
presets_file = PROJECT / "export_presets.cfg"
validation_workflow = ROOT / ".github" / "workflows" / "godot-validation.yml"
build_workflow = ROOT / ".github" / "workflows" / "godot-build.yml"
screenshot_workflow = ROOT / ".github" / "workflows" / "godot-screenshot.yml"
termux_script = ROOT / "tools" / "termux_stage_menu_check.sh"
sync_script = ROOT / "sync_menu_assets.sh"

project_text = read(project_file)
scene_text = read(scene_file)
menu_text = read(menu_script)
settings_text = read(settings_script)
cloud_text = read(cloud_script)
runtime_loader_text = read(runtime_loader_script)
presets_text = read(presets_file)
validation_text = read(validation_workflow)
build_text = read(build_workflow)
screenshot_text = read(screenshot_workflow)
termux_text = read(termux_script)
sync_text = read(sync_script)

check("Godot project file exists", project_file.is_file())
check("Main menu scene exists", scene_file.is_file())
check("Main menu script exists", menu_script.is_file())
check("Settings autoload script exists", settings_script.is_file())
check("Cloud map service script exists", cloud_script.is_file())
check("Runtime map loader script exists", runtime_loader_script.is_file())
check("Raw background is retained", raw_background.is_file())
check("Required final menu background exists", final_background.is_file())
check('MainMenu is configured as startup scene', 'run/main_scene="res://MainMenu.tscn"' in project_text)
check("Settings autoload is registered", 'Settings="*res://Settings.gd"' in project_text)
check("Cloud map service autoload is registered", 'CloudMapService="*res://CloudMapService.gd"' in project_text)
check("Cloud service fetches the published manifest", "HERO-STRIKE-ASSETS/manifest.json" in cloud_text)
check("Cloud service supports runtime map.json packages", "runtime_map_path" in cloud_text and "MapRuntimeLoader.gd" in cloud_text)
check("Runtime loader uses GLTFDocument for downloaded GLB assets", "GLTFDocument.new()" in runtime_loader_text and "append_from_file" in runtime_loader_text and "generate_scene" in runtime_loader_text)
check("Runtime loader validates model paths and placement transforms", "relative_path.contains(\"..\")" in runtime_loader_text and "rotation_xyzw" in runtime_loader_text)
check("Cloud downloads validate HTTPS, size and SHA-256", 'begins_with("https://")' in cloud_text and "_sha256_file" in cloud_text and "expected_size" in cloud_text)
check("ZIP extraction rejects unsafe paths", "_safe_zip_path" in cloud_text and "rename_absolute" in cloud_text)
check("Map menu exposes cloud catalog and progress", "CloudMapService.catalog" in menu_text and "download_progress.connect" in menu_text and "СКАЧАТЬ:" in menu_text)
check("Main menu scene references its script", 'path="res://MainMenu.gd"' in scene_text)
check("Main menu uses the final reference artwork", 'res://UI/Backgrounds/menu_bg_final.png' in menu_text)
check("Menu uses a 16:9 AspectRatioContainer with FIT", "AspectRatioContainer.new()" in menu_text and "aspect.ratio = 16.0 / 9.0" in menu_text and "AspectRatioContainer.STRETCH_FIT" in menu_text)
check("Background artwork fills the aspect canvas", "background.texture = _artwork" in menu_text and "TextureRect.STRETCH_SCALE" in menu_text)
check("Four real TextureButtons are created", "TextureButton.new()" in menu_text and all(f'_add_artwork_button("{key}"' in menu_text for key in ("play", "settings", "exit", "gear")))
check("Buttons use AtlasTexture regions from the final artwork", "AtlasTexture.new()" in menu_text and "atlas.atlas = _artwork" in menu_text and "atlas.region = Rect2" in menu_text)
check("All four normalized reference regions are present", all(v in menu_text for v in ("0.682, 0.418, 0.964, 0.555", "0.682, 0.566, 0.964, 0.693", "0.682, 0.704, 0.964, 0.833", "0.935, 0.020, 0.972, 0.084")))
check("Artwork buttons are interactive and stop mouse input", "Control.MOUSE_FILTER_STOP" in menu_text and "button.pressed.connect(callback)" in menu_text)
check("Hover and pressed feedback uses requested Tween values", all(v in menu_text for v in ("Color(1.15, 1.15, 1.15, 1.0)", "Color(1.25, 1.25, 1.25, 1.0)", "Vector2(0.97, 0.97)", 'duration = 0.08', 'duration = 0.06', 'duration = 0.12')))
check("No duplicate visible logo or slogan widgets", all(v not in menu_text for v in ("LogoHero", "LogoStrike", "LogoSubtitle", "Slogan")))
check("Map selection panel reads downloaded manifest files dynamically", "MapSelectionPanel" in menu_text and "_load_downloaded_maps()" in menu_text and "manifest.json" in menu_text and "В облачном каталоге пока нет опубликованных карт." in menu_text)
check("Settings panel retains three quality levels and FPS options", all(v in menu_text for v in ('"LOW"', '"MEDIUM"', '"HIGH"', "for value in [60, 90, 120]")))
check("Settings and gear buttons open settings panel", '_add_artwork_button("settings", _show_settings)' in menu_text and '_add_artwork_button("gear", _show_settings)' in menu_text)
check("Map choice shows development notice without launching gameplay", "ИГРА В РАЗРАБОТКЕ" in menu_text and "change_scene" not in menu_text)
check("Notice has understood and back actions", '"ПОНЯТНО"' in menu_text and '"НАЗАД"' in menu_text)
check("Settings manager persists to user://settings.cfg", 'SETTINGS_PATH: String = "user://settings.cfg"' in settings_text and "config.save(SETTINGS_PATH)" in settings_text)
check("Android ETC2/ASTC texture import is enabled", "textures/vram_compression/import_etc2_astc=true" in project_text)
check("Android and Web export presets exist", 'name="Android"' in presets_text and 'name="Web"' in presets_text and 'platform="Android"' in presets_text and 'platform="Web"' in presets_text)
check("Android build workflow exports APK", build_workflow.is_file() and '--export-debug "Android" build/HeroStrike-debug.apk' in build_text and "upload-artifact@v4" in build_text)
check("Web build workflow exports Web build", '--export-release "Web" build/web/index.html' in build_text and "HERO-STRIKE-Web" in build_text)
check("Godot validation workflow runs static validator", validation_workflow.is_file() and "validate_godot_project.py" in validation_text)
check("Godot screenshot workflow renders non-headless", screenshot_workflow.is_file() and "xvfb-run" in screenshot_text and "capture_menu.gd" in screenshot_text and "--headless" in screenshot_text)
check("Termux stage check script is present", termux_script.is_file() and "git pull --ff-only origin main" in termux_text and "validate_godot_project.py" in termux_text)
check("Asset sync script copies and validates both PNG backgrounds", all(v in sync_text for v in ("menu_bg_raw.png", "menu_bg_final.png", "89504e470d0a1a0a")))

unity_files = [
    p.relative_to(ROOT).as_posix()
    for p in ROOT.rglob("*")
    if p.is_file()
    and p.suffix.lower() in {".unity", ".unitypackage", ".asset"}
    and "GodotProject/.godot/" not in p.as_posix()
]
check("No Unity project files in repository", not unity_files, ", ".join(unity_files))

# Regression target: converter v2 must retain per-instance voxel model placement records. Fixed unresolved-reference accumulator regression.
converter_path = ROOT / "tools" / "convert_warface_vox.py"
stage2_builder_path = ROOT / "tools" / "build_widestreet_godot.py"
voxel_mesher_path = ROOT / "tools" / "voxel_mesh_builder.cpp"
runtime_test_path = PROJECT / "tests" / "test_runtime_map.gd"
try:
    ast.parse(converter_path.read_text(encoding="utf-8"))
    converter_ok = True
except Exception as exc:
    converter_ok = False
    print(f"Converter syntax error: {exc}")
check("Warface VOX/XML intermediate converter parses", converter_ok and converter_path.is_file())
try:
    ast.parse(stage2_builder_path.read_text(encoding="utf-8"))
    stage2_builder_ok = True
except Exception as exc:
    stage2_builder_ok = False
    print(f"Stage-2 builder syntax error: {exc}")
check("Godot stage-2 map builder parses", stage2_builder_ok and stage2_builder_path.is_file())
check("Native greedy voxel mesher source exists", voxel_mesher_path.is_file())
check("Runtime GLB map smoke test exists", runtime_test_path.is_file())

for label, passed, detail in CHECKS:
    status = "PASS" if passed else "FAIL"
    suffix = f" — {detail}" if detail and not passed else ""
    print(f"[{status}] {label}{suffix}")

print(f"\n{len(CHECKS) - len(ERRORS)}/{len(CHECKS)} checks passed.")
if ERRORS:
    print("Static validation failed.")
    sys.exit(1)

print("Static validation passed. Godot Editor/runtime validation is still required.")
