# Stage A.3 — Teardown calibration capture gate

This gate is deliberately fail-closed. It validates a capture payload's structure and the four fixed calibration markers. It does **not** prove that the JSON came from the game, infer XML semantics, approve a VOX pivot/axis conversion, or approve any map spawn.

## Required calibration fixture

Create/load an asymmetric calibration scene in the exact Teardown build used for the source maps. It must contain tagged marker locations with these world positions (meters):

| Marker | Expected world position |
|---|---:|
| origin | [0, 0, 0] |
| x_axis_3m | [3, 0, 0] |
| y_axis_5m | [0, 5, 0] |
| z_axis_7m | [0, 0, 7] |

It must also expose shapes tagged/recorded as `root`, `nested_group`, `nested_shape`, and `voxel_scale_probe`. The last shape must have a known non-cubic voxel size so axis swaps and voxel scale can be detected. Include nested non-commuting rotations and a non-zero translation in the scene.

## Capture from Teardown\n\nThe read-only Lua probe is `tools/teardown_calibration_probe.lua`. Load it as a level script in the calibration scene and run the level. It looks up the exact `HS_CAL_*` Location/Shape tags listed in the script and prints a JSON fragment between `HS_CAL_CAPTURE_BEGIN` and `HS_CAL_CAPTURE_END`. Copy that fragment's `markers` and `shapes` into the full capture document below. The probe records shape-local transforms (Teardown defines these in body space), shape world transforms, parent body world transforms, voxel dimensions/scale, and world AABB. It does not determine the scene file hash or game build; those must be recorded separately from the actual source installation.\n\n## Capture JSON contract

See `tests/test_calibration_gate.py` for the exact required fields. The payload must include:
- exact Teardown version and build identifier (no placeholders);
- UTC capture time and SHA-256 of the calibration scene file;
- world positions of all four markers;
- local and world position/quaternion for each required shape;
- voxel grid dimensions, observed voxel scale in meters, and world AABB.

Run:

```bash
python tools/calibration_gate.py calibration_capture.json --output calibration_gate_report.json
```

A successful exit means only `capture_payload_validated_for_review`. The output always keeps `world_transform_approved=false` and `spawn_approved=false`. A separate manual review must compare the measurements with the exact source scene and confirm Teardown version/provenance before any map transform policy is approved.

## Why this gate exists

The public Teardown API documents shape local/world transforms, world AABB bounds, and voxel dimensions/scale. It does not by itself specify how these two particular maps' XML transforms, VOX pivots, or nested prefab transforms were authored/interpreted. Those must be measured in the matching source-engine build.
