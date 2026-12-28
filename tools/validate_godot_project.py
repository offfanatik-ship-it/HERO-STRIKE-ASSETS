#!/usr/bin/env python3
"""Static integrity checks for the HERO STRIKE Godot menu and export setup."""
from pathlib import Path
import re
import sys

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
cloud_script = PROJECT / "CharacterCloud.gd"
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
check("Cloud character installer exists", cloud_script.is_file())
check("Raw background is retained", raw_background.is_file())
check("Required final menu background exists", final_background.is_file())
check('MainMenu is configured as startup scene', 'run/main_scene="res://MainMenu.tscn"' in project_text)
check("Settings autoload is registered", 'Settings="*res://Settings.gd"' in project_text)
check("Character cloud installer is registered", 'CharacterCloud="*res://CharacterCloud.gd"' in project_text)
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
check("Map selection panel reads downloaded manifest files dynamically", "MapSelectionPanel" in menu_text and "_load_downloaded_maps()" in menu_text and "manifest.json" in menu_text and "Карты не загружены. Скачайте ресурсы." in menu_text)
check("Settings panel retains LOW/MEDIUM/ULTRA and FPS options", all(v in menu_text for v in ('"LOW"', '"MEDIUM"', '"ULTRA"', "for value in [60, 90, 120]")))
check("Settings and gear buttons open settings panel", '_add_artwork_button("settings", _show_settings)' in menu_text and '_add_artwork_button("gear", _show_settings)' in menu_text)
check("Map choice shows development notice without launching gameplay", "ИГРА В РАЗРАБОТКЕ" in menu_text and "change_scene" not in menu_text)
check("Notice has understood and back actions", '"ПОНЯТНО"' in menu_text and '"НАЗАД"' in menu_text)
check("Settings manager persists quality, FPS, map and character", 'SETTINGS_PATH: String = "user://settings.cfg"' in settings_text and "config.save(SETTINGS_PATH)" in settings_text and '"selected_character"' in settings_text)
check("Main menu waits for mandatory cloud models before showing", "await _install_required_models()" in menu_text and "await CharacterCloud.install_base_models()" in menu_text and "if success:" in menu_text)
check("Main menu hit targets stay hidden during mandatory cloud install", "for button in _main_buttons" in menu_text and "button.hide()" in menu_text and "func _install_required_models()" in menu_text)
variants_ignore = PROJECT / "Assets" / "Characters" / "Variants" / ".gdignore"
check("Character GLB variants are excluded from Godot import and APK resources", variants_ignore.is_file() and (variants_ignore.read_text(encoding="utf-8").strip() == ""))
check("APK cloud-only verification script is present", (ROOT / "tools" / "verify_apk_cloud_only.py").is_file())
check("Downloaded character models can be instantiated from Android app storage", "func instantiate_character(" in cloud_text and "GLTFDocument.new()" in cloud_text and "append_from_file(ProjectSettings.globalize_path(model_path)" in cloud_text)
check("Cloud installer validates SHA256 and GLB signatures", "_sha256_file(file)" in cloud_text and '"glTF"' in cloud_text and "expected_size" in cloud_text and "_file_matches(temp_path, expected_size, expected_hash)" in cloud_text and "HashingContext.HASH_SHA256" in cloud_text)
check("Cloud installer blocks menu until all required characters are present", "required_character_count" in cloud_text and "Не хватает моделей" in cloud_text)
check("Character selection follows map selection", '_add_artwork_button("play", _show_maps)' in menu_text and "func _on_map_selected" in menu_text and "_show_characters()" in menu_text and "func _on_character_selected" in menu_text)
check("HD settings install MEDIUM and ULTRA variants", '"УСТАНОВИТЬ HD-МОДЕЛИ"' in menu_text and "CharacterCloud.install_hd_models()" in menu_text)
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

for label, passed, detail in CHECKS:
    status = "PASS" if passed else "FAIL"
    suffix = f" — {detail}" if detail and not passed else ""
    print(f"[{status}] {label}{suffix}")

print(f"\n{len(CHECKS) - len(ERRORS)}/{len(CHECKS)} checks passed.")
if ERRORS:
    print("Static validation failed.")
    sys.exit(1)

print("Static validation passed. Godot Editor/runtime validation is still required.")
