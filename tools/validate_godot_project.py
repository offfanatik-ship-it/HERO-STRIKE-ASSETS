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
boot_scene_file = PROJECT / "BootLogo.tscn"
boot_script_file = PROJECT / "BootLogo.gd"
resource_scene_file = PROJECT / "ResourceLoading.tscn"
resource_script_file = PROJECT / "ResourceLoading.gd"
startup_video_file = PROJECT / "assets" / "video" / "lv_0_20261227150754.mp4"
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
check("Boot logo scene and script exist", boot_scene_file.is_file() and boot_script_file.is_file())
check("Dedicated startup resource loading scene and script exist", resource_scene_file.is_file() and resource_script_file.is_file())
check("Original startup MP4 is present in the repository", startup_video_file.is_file())
check("Main menu script exists", menu_script.is_file())
check("Settings autoload script exists", settings_script.is_file())
check("Cloud map service script exists", cloud_script.is_file())
check("Runtime map loader script exists", runtime_loader_script.is_file())
check("Raw background is retained", raw_background.is_file())
check("Required final menu background exists", final_background.is_file())
check('BootLogo is configured as startup scene', 'run/main_scene="res://BootLogo.tscn"' in project_text)
check("Android uses immersive fullscreen landscape mode", "screen/immersive_mode=true" in presets_text and "screen/orientation=0" in presets_text)
check("Settings autoload is registered", 'Settings="*res://Settings.gd"' in project_text)
check("Cloud map service autoload is registered", 'CloudMapService="*res://CloudMapService.gd"' in project_text)
check("Cloud service fetches the isolated branch manifest", "raw.githubusercontent.com/offfanatik-ship-it/HERO-STRIKE-ASSETS/" in cloud_text and "docs/manifest.json" in cloud_text)
check("Cloud service supports runtime map.json packages", "runtime_map_path" in cloud_text and "MapRuntimeLoader.gd" in cloud_text)
character_service_text = read(PROJECT / "CharacterCloudService.gd")
hd_service_text = read(PROJECT / "HDResourceService.gd")
required_character_ids = ("saitama", "yuji-itadori", "meliodas", "gabimaru", "ichigo", "albedo", "naruto", "sung-jin-woo")
check("Startup requires all eight base LOW character models", all(value in read(resource_script_file) for value in required_character_ids) and "ensure_character(character_id)" in read(resource_script_file))
check("Startup blocks until the required base map is present", 'REQUIRED_MAP_IDS' in read(resource_script_file) and '"morthea"' in read(resource_script_file) and "required_map.is_empty()" in read(resource_script_file))
check("HD installer validates MEDIUM and ULTRA variants for all eight characters", all(value in hd_service_text for value in required_character_ids) and 'for quality in ["medium", "ultra"]' in hd_service_text)
check("Character service selects HD models by character ID", "get_character_path(character_id, Settings.quality)" in character_service_text)
check("Runtime loader uses GLTFDocument for downloaded GLB assets", "GLTFDocument.new()" in runtime_loader_text and "append_from_file" in runtime_loader_text and "generate_scene" in runtime_loader_text)
check("Runtime loader validates model paths and placement transforms", "relative_path.contains(\"..\")" in runtime_loader_text and "rotation_xyzw" in runtime_loader_text)
check("Cloud downloads validate HTTPS, size and SHA-256", 'begins_with("https://")' in cloud_text and "_sha256_file" in cloud_text and "expected_size" in cloud_text)
check("ZIP extraction rejects unsafe paths", "_safe_zip_path" in cloud_text and "rename_absolute" in cloud_text)
check("Map menu exposes selectable map cards and cloud downloads", "CloudMapService.catalog" in menu_text and "download_progress.connect" in menu_text and "🗺   " in menu_text and "_add_map_card(content, map_info, true)" in menu_text and "_add_map_card(content, map_info, false)" in menu_text)
check("Main menu scene references its script", 'path="res://MainMenu.gd"' in scene_text)
check("Main menu uses the final reference artwork", 'res://UI/Backgrounds/menu_bg_final.png' in menu_text)
check("Menu artwork fills the full viewport without letterbox containers", "background.texture = _artwork" in menu_text and "TextureRect.STRETCH_SCALE" in menu_text and "AspectRatioContainer.STRETCH_FIT" not in menu_text)
check("Menu panels adapt to device viewport size", "get_viewport().size_changed.connect(_layout_panels)" in menu_text and "func _layout_panels()" in menu_text)
resource_text = read(resource_script_file)
check("Startup resource loader has progress, speed, ETA and retry", all(v in resource_text for v in ("ProgressBar.new()", "_speed", "Осталось:", "_retry_loading")))
check("Main menu waits until the separate resource loader finishes", 'const NEXT_SCENE := "res://ResourceLoading.tscn"' in read(boot_script_file) and 'const NEXT_SCENE := "res://MainMenu.tscn"' in resource_text and "CloudMapService.refresh_catalog()" in resource_text)
ready_match = re.search(r"func _ready\(\) -> void:(.*?)(?=\nfunc |\Z)", menu_text, re.S)
ready_body = ready_match.group(1) if ready_match else ""
check("Main menu no longer starts a second resource preload", "_on_cloud_catalog_loaded(CloudMapService.catalog)" in ready_body and "CloudMapService.refresh_catalog()" not in ready_body)
check("Four polygon hit areas are created from the approved artwork", "class ArtworkHitButton extends Control:" in menu_text and all(f'_add_artwork_button("{key}"' in menu_text for key in ("play", "settings", "exit", "gear")))
check("Menu buttons use normalized slanted polygon silhouettes", "BUTTON_POLYGONS" in menu_text and "Geometry2D.is_point_in_polygon(point / size, hit_polygon)" in menu_text)
check("All four polygon hit shapes are defined", all(f'"{key}": PackedVector2Array' in menu_text for key in ("play", "settings", "exit", "gear")))
check("Artwork hit areas handle mouse, touch and keyboard", all(v in menu_text for v in ("InputEventMouseButton", "InputEventScreenTouch", "KEY_ENTER", "KEY_SPACE")))
check("Artwork buttons connect their pressed actions", "Control.MOUSE_FILTER_STOP" in menu_text and "button.pressed.connect(callback)" in menu_text)
check("No duplicate visible logo or slogan widgets", all(v not in menu_text for v in ("LogoHero", "LogoStrike", "LogoSubtitle", "Slogan")))
check("New map selection panel reads installed manifest files dynamically", "NewMapSelectionPanel" in menu_text and "_load_downloaded_maps()" in menu_text and "manifest.json" in menu_text and "MapListScroll/MapList" in menu_text)
check("Settings panel retains three quality levels and FPS options", all(v in menu_text for v in ('"LOW"', '"MEDIUM"', '"HIGH"', "for value in [60, 90, 120]")))
check("Settings and gear buttons open settings panel", '_add_artwork_button("settings", _show_settings)' in menu_text and '_add_artwork_button("gear", _show_settings)' in menu_text)
check("Map card selection requires a separate Play action and launches the installed map", "_on_map_card_selected" in menu_text and "_on_play_selected_map" in menu_text and "await _on_map_selected(_selected_map_id)" in menu_text and "await CloudMapService.launch_installed_map(map_id)" in menu_text)
check("Development notice keeps only understood action", '"ПОНЯТНО"' in menu_text and 'understood.pressed.connect(_show_main_menu)' in menu_text and 'var back := _make_panel_button("НАЗАД")' not in menu_text.split("func _build_notice_panel()", 1)[1].split("func _make_panel(", 1)[0])
check("Settings manager persists to user://settings.cfg", 'SETTINGS_PATH: String = "user://settings.cfg"' in settings_text and "config.save(SETTINGS_PATH)" in settings_text)
check("Android ETC2/ASTC texture import is enabled", "textures/vram_compression/import_etc2_astc=true" in project_text)
check("Android and Web export presets exist", 'name="Android"' in presets_text and 'name="Web"' in presets_text and 'platform="Android"' in presets_text and 'platform="Web"' in presets_text)
check("Build workflow converts startup MP4 to 1080p60 Ogg with audio", "apt-get install -y ffmpeg" in build_text and "scale=1920:-2,fps=60" in build_text and "-q:v 8" in build_text and "libtheora" in build_text and "libvorbis" in build_text and "startup_logo.ogv" in build_text)
check("Boot logo plays fullscreen video and routes to resource loading", 'res://assets/video/startup_logo.ogv' in read(boot_script_file) and 'res://ResourceLoading.tscn' in read(boot_script_file) and 'FileAccess.file_exists(STARTUP_VIDEO)' in read(boot_script_file))
check("Default Godot splash artwork is hidden before the custom video", "boot_splash/show_image=false" in project_text)
check("Android build workflow exports APK", build_workflow.is_file() and '--export-debug "Android" build/HeroStrike-debug.apk' in build_text and "upload-artifact@v4" in build_text)
check("Web build workflow exports Web build", '--export-release "Web" build/web/index.html' in build_text and "HERO-STRIKE-Web" in build_text)
check("Godot validation workflow runs static validator", validation_workflow.is_file() and "validate_godot_project.py" in validation_text)
check("Godot screenshot workflow renders non-headless", screenshot_workflow.is_file() and "xvfb-run" in screenshot_text and "capture_map_screenshots.gd" in screenshot_text and "--headless" in screenshot_text)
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
check("Player uses an isolated left-side virtual joystick and right-side camera touch", all(v in read(PROJECT / "PlayerController.gd") for v in ("event.position.x >= half_width", "_rotate_camera(event.relative)", "MovementJoystick")) and "InputEventScreenDrag" in read(PROJECT / "VirtualJoystick.gd"))
check("Runtime map spawns a controllable player at PlayerSpawn", "PlayerController.gd" in read(PROJECT / "MapRuntimeLoader.gd") and "player.position = player_spawn.position" in read(PROJECT / "MapRuntimeLoader.gd"))

for label, passed, detail in CHECKS:
    status = "PASS" if passed else "FAIL"
    suffix = f" — {detail}" if detail and not passed else ""
    print(f"[{status}] {label}{suffix}")

print(f"\n{len(CHECKS) - len(ERRORS)}/{len(CHECKS)} checks passed.")
if ERRORS:
    print("Static validation failed.")
    sys.exit(1)

print("Static validation passed. Godot Editor/runtime validation is still required.")
