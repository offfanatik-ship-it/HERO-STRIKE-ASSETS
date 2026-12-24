# HERO STRIKE — WebGL browser prototype

## Build target
- Unity Editor: `6000.0.34f1`
- Project folder: `UnityProject`
- Scene: `Assets/Scenes/Bootstrap.unity`
- Target: WebGL
- Build output from the editor menu: `Builds/WebGL`

## Automatic browser settings
The editor script `Assets/Editor/WebBuildConfigurator.cs` applies these settings before a WebGL build:
- Gzip compression with decompression fallback
- Browser data caching enabled
- WebAssembly threads disabled (no COOP/COEP headers required)
- 256 MB WebAssembly memory budget

In the Unity Editor, the same settings can be applied from **HERO STRIKE → Configure Web Prototype**.

## Mobile-browser test
1. Build the project for WebGL using Unity Build Automation or the editor menu.
2. Upload the complete contents of `Builds/WebGL` to a static web host. Do not upload only `index.html`; the Build, TemplateData, and other generated files are required.
3. Open the hosted page in a current Android browser with WebGL 2 support.
4. Rotate the phone to landscape before starting the match.
5. On the left side, drag to move. Drag on the right side to rotate the view. Use FIRE, JUMP, RELOAD, and HEAL on the right HUD.

## Current prototype scope
This is an early playable browser test: a procedural island, simple blockout town and trees, a capsule placeholder for the player, bot opponents, basic shooting, health/ammo, loot, and a shrinking safe zone. It is not yet a finished 5v5 multiplayer game and does not yet include final character animation, full weapon models, or online matchmaking.

The WebGL build uses a lighter scene density than the Android target to reduce browser load. Android remains a separate build target in the same Unity project.
