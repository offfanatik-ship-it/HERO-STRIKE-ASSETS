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
background_file = PROJECT / "UI" / "Backgrounds" / "menu_bg_raw.png"
presets_file = PROJECT / "export_presets.cfg"
validation_workflow = ROOT / ".github" / "workflows" / "godot-validation.yml"
build_workflow = ROOT / ".github" / "workflows" / "godot-build.yml"
termux_script = ROOT / "tools" / "termux_stage_menu_check.sh"

project_text = read(project_file)
scene_text = read(scene_file)
menu_text = read(menu_script)
settings_text = read(settings_script)
presets_text = read(presets_file)
validation_text = read(validation_workflow)
build_text = read(build_workflow)
termux_text = read(termux_script)

check("Godot project file exists", project_file.is_file())
check("Main menu scene exists", scene_file.is_file())
check("Main menu script exists", menu_script.is_file())
check("Settings autoload script exists", settings_script.is_file())
check("Required raw menu background exists", background_file.is_file())
check('MainMenu is configured as startup scene', 'run/main_scene="res://MainMenu.tscn"' in project_text)
check("Settings autoload is registered", re.search(r'^Settings="\*res://Settings\.gd"$', project_text, re.MULTILINE) is not None)
check("Main menu scene references its script", 'path="res://MainMenu.gd"' in scene_text)
check("Main menu loads approved raw background", 'res://UI/Backgrounds/menu_bg_raw.png' in menu_text)
check("No forbidden final background reference", "menu_bg_final.png" not in menu_text and "menu_bg_final.png" not in project_text)
check("Logo is split into white HERO and purple STRIKE", 'hero.text = "HERO"' in menu_text and 'strike.text = " STRIKE"' in menu_text and "LogoSubtitle" in menu_text and "TACTICAL ANIME 5V5" in menu_text)
check("Requested Russian slogan is present", "СРАЖАЙСЯ ВМЕСТЕ С ЛЕГЕНДАМИ!" in menu_text)
check("Main buttons are built as a right-side vertical group", 'anchor_left = 0.68' in menu_text and 'anchor_right = 0.965' in menu_text and '"ИГРАТЬ"' in menu_text and '"НАСТРОЙКИ"' in menu_text and '"ВЫХОД"' in menu_text)
check("Play button uses gold style and other main buttons use blue", '"ИГРАТЬ", _show_maps, "gold"' in menu_text and '"НАСТРОЙКИ", _show_settings, "blue"' in menu_text and '"ВЫХОД", _on_exit_pressed, "blue"' in menu_text)
check("Settings gear shortcut remains", 'gear.name = "SettingsShortcut"' in menu_text and 'gear.pressed.connect(_show_settings)' in menu_text)
check("Both map IDs are present", "golden_pavilion" in menu_text and "imperial_china_village" in menu_text)
check("Gameplay is not launched before map selection", "ИГРА В РАЗРАБОТКЕ" in menu_text and "change_scene" not in menu_text)
check("Supported FPS options are defined", all(str(fps) in settings_text for fps in (60, 90, 120)))
check("Three graphics quality presets are defined", all(name in settings_text for name in ("QUALITY_LOW", "QUALITY_MEDIUM", "QUALITY_HIGH")))
check("Settings persist to user://settings.cfg", 'SETTINGS_PATH: String = "user://settings.cfg"' in settings_text and "config.save(SETTINGS_PATH)" in settings_text)
check("Android ETC2/ASTC texture import is enabled", "textures/vram_compression/import_etc2_astc=true" in project_text)\ncheck("Android and Web export presets exist", 'name="Android"' in presets_text and 'name="Web"' in presets_text and 'platform="Android"' in presets_text and 'platform="Web"' in presets_text)
check("Android build workflow exports APK", build_workflow.is_file() and '--export-debug "Android" build/HeroStrike-debug.apk' in build_text and "upload-artifact@v4" in build_text)
check("Web build workflow exports Web build", '--export-release "Web" build/web/index.html' in build_text and "HERO-STRIKE-Web" in build_text)
check("Godot validation workflow runs static validator", validation_workflow.is_file() and "validate_godot_project.py" in validation_text)
check("Termux sync/check script is present", termux_script.is_file() and "git pull --ff-only origin main" in termux_text and "validate_godot_project.py" in termux_text)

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
