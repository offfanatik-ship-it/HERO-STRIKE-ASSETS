#!/usr/bin/env python3
"""Static integrity checks for the HERO STRIKE Godot project.

This does not replace opening/running the project in Godot Editor.
Run from the repository root: python tools/validate_godot_project.py
"""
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

project_text = read(project_file)
scene_text = read(scene_file)
menu_text = read(menu_script)
settings_text = read(settings_script)

check("Godot project file exists", project_file.is_file())
check("Main menu scene exists", scene_file.is_file())
check("Main menu script exists", menu_script.is_file())
check("Settings autoload script exists", settings_script.is_file())
check("Required raw menu background exists", background_file.is_file())
check(
    "MainMenu is configured as startup scene",
    'run/main_scene="res://MainMenu.tscn"' in project_text,
)
check(
    "Settings autoload is registered",
    re.search(r'^Settings="\*res://Settings\.gd"$', project_text, re.MULTILINE) is not None,
)
check(
    "Main menu scene references its script",
    'path="res://MainMenu.gd"' in scene_text,
)
check(
    "Main menu loads the approved raw background",
    'res://UI/Backgrounds/menu_bg_raw.png' in menu_text,
)
check(
    "No forbidden final background reference",
    "menu_bg_final.png" not in menu_text and "menu_bg_final.png" not in project_text,
)
check(
    "Both map IDs are present",
    "golden_pavilion" in menu_text and "imperial_china_village" in menu_text,
)
check(
    "Gameplay is not launched before map selection",
    "ИГРА В РАЗРАБОТКЕ" in menu_text and "change_scene" not in menu_text,
)
check(
    "Supported FPS options are defined",
    all(str(fps) in settings_text for fps in (60, 90, 120)),
)
check(
    "Three graphics quality presets are defined",
    all(name in settings_text for name in ("QUALITY_LOW", "QUALITY_MEDIUM", "QUALITY_HIGH")),
)

# Detect accidental Unity project/build files without rejecting ordinary words
# in documentation or asset names.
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
