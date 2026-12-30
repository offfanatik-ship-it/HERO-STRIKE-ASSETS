# HERO STRIKE BUILD SYSTEM

A separate control-panel prototype for the HERO STRIKE Unreal build infrastructure.

## Current state

- The web control panel is a static frontend.
- It does not currently have a build worker, persistent object storage, Unreal Engine binaries, Android SDK/NDK/JDK, or an APK artifact pipeline.
- Build and upload actions are intentionally disabled until real backend services are provisioned.
- No billing-enabled cloud resources are created by this project.
- This work is isolated on the `hero-strike-build-system` branch. It does not change `main` or the GitGud project.

## Intended architecture

1. Web control panel.
2. Authenticated orchestration API.
3. Dedicated Linux x86_64 build workers with persistent scratch disks.
4. Private object storage (target 100 GB) for engine archives, toolchains, projects, logs, and APKs.
5. Unreal Automation Tool / BuildCookRun Android pipeline.
6. Artifact validation and download.

A static website cannot itself provide CPU time, memory, or persistent disk capacity. The infrastructure must be supplied by an actual provider and must fit its free-tier limits; no unlimited free 24-hour Unreal build capacity is assumed.
