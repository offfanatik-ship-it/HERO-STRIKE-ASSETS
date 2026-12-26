# HERO STRIKE CLOUD — static resource catalog

This branch contains a static website only. It does not deploy a VPS, API, or storage backend, and it does not claim that any map is downloadable yet.

## Publish with GitHub Pages (no VPS, no Cloudflare)
1. Open repository Settings → Pages.
2. Choose **Deploy from a branch**.
3. Select branch **hero-strike-cloud-site** and folder **/docs**.
4. Save and wait for GitHub Pages to publish the site. The URL will appear in Settings → Pages.

## Add a verified map
Edit docs/manifest.json. Add a map entry only after the actual downloadable package is uploaded to a public HTTPS file host and its size and SHA-256 are verified.

Example map object:

    { "id": "map_id", "title": "Map title", "description": "Verified map package", "files": [{ "variant": "high", "url": "https://example.org/map_high.glb", "size": 123456, "sha256": "64-character-lowercase-sha256" }] }

Do not put private access keys or credentials in this repository. Do not list diagnostic GLB previews as finished maps. The game-side loader must independently validate downloaded size and SHA-256 before activating a map.
