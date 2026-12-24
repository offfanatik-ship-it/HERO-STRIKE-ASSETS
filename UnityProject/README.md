# HERO STRIKE — Battle Royale (Unity 6)

This is the shared Unity project for Android and the browser prototype (WebGL). The web target is built separately and does not replace Android.

## Included prototype systems
- Unity 6 project foundation with URP, Input System and Addressables.
- Runtime-generated test arena with placeholder buildings and trees.
- Third-person player controller, camera and touch controls.
- Prototype weapons, ammunition, reload, armor, healing and pickups.
- Local combat bots and basic battle-royale match/safe-zone systems.

## Open and build
The Unity project root is this folder: `UnityProject`.
Open it with Unity Editor **6000.0.34f1**.
For Unity Build Automation, set **Project subfolder path** to `UnityProject` and create a separate target configuration for each platform. Android uses APK output; the browser prototype uses WebGL.

## Browser prototype (WebGL)
- The editor script `Assets/Editor/WebBuildConfigurator.cs` applies WebGL settings automatically before a WebGL build.
- It uses Gzip with decompression fallback, browser data caching, 512 MB WebAssembly memory, and disables WebGL threads to avoid requiring COOP/COEP hosting headers.
- Mobile touch HUD is already part of the runtime prototype: left side moves, right side looks, and FIRE/JUMP/RELOAD/HEAL buttons are shown in-game.
- In Unity Build Automation, add a second build configuration using the same repository and `UnityProject` subfolder, but select **WebGL** as the target platform. Choose a supported builder OS (Windows 11 24H2 or macOS Sequoia/Tahoe according to Unity's current platform matrix).
- The WebGL build output is a website bundle (including `index.html`), not an APK. It must be uploaded to a static web host before it can be opened from an Android phone.
- For a local editor build, use **HERO STRIKE > Build Web Prototype (Development)**. Output: `Builds/WebGL`.


## Status
This is an early playable prototype foundation, not a finished PUBG/Fortnite-scale game. Character models, animation, aircraft/parachute drop, complete inventory, multiplayer networking, matchmaking and production authentication remain unfinished. The APK has not yet been successfully built or device-tested.
