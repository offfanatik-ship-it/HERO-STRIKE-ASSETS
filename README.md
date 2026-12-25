# HERO STRIKE 5V5 — Unity project and shared assets

The Unity 6 Android project is stored in **`UnityProject/`**. Its root contains the required `Assets/`, `Packages/` and `ProjectSettings/` folders.

## Unity Build Automation
- Repository: `offfanatik-ship-it/HERO-STRIKE-ASSETS`
- Project subfolder path: `UnityProject`
- Unity version: `6000.0.34f1` (or auto-detect from ProjectVersion.txt)
- Target platform: Android
- Output: APK (disable AAB output)

## Shared source assets
The original shared asset library remains in `assets/`, with license copies in `licenses/`. Unity-importable copies of the current character, building, prop and texture assets are also included under `UnityProject/Assets/Art/`.

## Project status
This repository contains an early Unity prototype. It is not yet a finished commercial game, and a successful Android build/device test has not yet been confirmed.

## Checkout repair verification
Unity Build Automation project and WebGL target checkout settings have been verified through the Unity API. A fresh WebGL build is being used to confirm that the actual Git checkout stage succeeds.


<!-- Git LFS checkout diagnostic enabled for Unity Build Automation investigation. -->

<!-- Trigger Unity SCM connection inspection after Git LFS objects verified. -->

<!-- Fresh WebGL build requested on 2026-12-25. -->
