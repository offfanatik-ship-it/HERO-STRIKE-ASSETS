#!/usr/bin/env python3
"""Fail-closed validator for Teardown calibration captures.

A passing report validates payload shape and fixture marker measurements only.
It never approves map transforms, VOX pivots, collision, or player spawns.
"""
from __future__ import annotations
import argparse
import json
import math
import re
from pathlib import Path

EXPECTED_MARKERS = {
    "origin": [0.0, 0.0, 0.0],
    "x_axis_3m": [3.0, 0.0, 0.0],
    "y_axis_5m": [0.0, 5.0, 0.0],
    "z_axis_7m": [0.0, 0.0, 7.0],
}
REQUIRED_SHAPES = {"root", "nested_group", "nested_shape", "voxel_scale_probe"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

class CalibrationError(ValueError):
    pass

def _finite_vector(value, length, label):
    if not isinstance(value, list) or len(value) != length:
        raise CalibrationError(f"{label}: expected an array of {length} numbers")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value):
        raise CalibrationError(f"{label}: values must be finite numbers")
    return [float(v) for v in value]

def _nonempty(value, label):
    if not isinstance(value, str) or not value.strip() or value.strip().lower() in {"unknown", "todo", "tbd", "record_exact_build_from_game_menu"}:
        raise CalibrationError(f"{label}: exact non-empty value is required")
    return value.strip()

def validate_capture(data):
    if not isinstance(data, dict):
        raise CalibrationError("capture root must be a JSON object")
    if data.get("schema_version") != 1:
        raise CalibrationError("schema_version must equal 1")
    engine = data.get("source_engine")
    if not isinstance(engine, dict) or engine.get("name") != "Teardown":
        raise CalibrationError("source_engine.name must be Teardown")
    _nonempty(engine.get("version"), "source_engine.version")
    _nonempty(engine.get("build_id"), "source_engine.build_id")
    capture = data.get("capture")
    if not isinstance(capture, dict) or capture.get("method") != "teardown_lua_api":
        raise CalibrationError("capture.method must be teardown_lua_api")
    _nonempty(capture.get("captured_at_utc"), "capture.captured_at_utc")
    scene_hash = capture.get("calibration_scene_sha256")
    if not isinstance(scene_hash, str) or not SHA256_RE.fullmatch(scene_hash):
        raise CalibrationError("capture.calibration_scene_sha256 must be a lowercase SHA-256")
    markers = data.get("markers")
    if not isinstance(markers, dict):
        raise CalibrationError("markers object is required")
    marker_errors = []
    for name, expected in EXPECTED_MARKERS.items():
        row = markers.get(name)
        if not isinstance(row, dict):
            marker_errors.append(f"missing marker {name}")
            continue
        actual = _finite_vector(row.get("world_position_m"), 3, f"markers.{name}.world_position_m")
        if any(abs(a-e) > 0.002 for a, e in zip(actual, expected)):
            marker_errors.append(f"{name} measured {actual}, expected {expected} (tolerance 0.002 m)")
    if marker_errors:
        raise CalibrationError("; ".join(marker_errors))

    shapes = data.get("shapes")
    if not isinstance(shapes, dict) or not REQUIRED_SHAPES.issubset(shapes):
        missing = sorted(REQUIRED_SHAPES - set(shapes or {})) if isinstance(shapes, dict) else sorted(REQUIRED_SHAPES)
        raise CalibrationError(f"missing calibration shapes: {', '.join(missing)}")
    for name in sorted(REQUIRED_SHAPES):
        row = shapes[name]
        if not isinstance(row, dict):
            raise CalibrationError(f"shapes.{name} must be an object")
        for frame in ("local_transform", "world_transform"):
            transform = row.get(frame)
            if not isinstance(transform, dict):
                raise CalibrationError(f"shapes.{name}.{frame} is required")
            _finite_vector(transform.get("position_m"), 3, f"shapes.{name}.{frame}.position_m")
            quat = _finite_vector(transform.get("rotation_quaternion_xyzw"), 4, f"shapes.{name}.{frame}.rotation_quaternion_xyzw")
            norm = math.sqrt(sum(x*x for x in quat))
            if abs(norm - 1.0) > 0.002:
                raise CalibrationError(f"shapes.{name}.{frame}: quaternion must be normalized (norm={norm:.6f})")
    voxel = shapes["voxel_scale_probe"]
    size = _finite_vector(voxel.get("size_voxels"), 3, "shapes.voxel_scale_probe.size_voxels")
    if any(v <= 0 or int(v) != v for v in size):
        raise CalibrationError("voxel_scale_probe.size_voxels must contain positive integers")
    scale = voxel.get("voxel_scale_m")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not math.isfinite(scale) or scale <= 0:
        raise CalibrationError("voxel_scale_probe.voxel_scale_m must be positive and finite")
    for key in ("bounds_min_world_m", "bounds_max_world_m"):
        _finite_vector(voxel.get(key), 3, f"shapes.voxel_scale_probe.{key}")
    bmin, bmax = voxel["bounds_min_world_m"], voxel["bounds_max_world_m"]
    if any(float(lo) >= float(hi) for lo, hi in zip(bmin, bmax)):
        raise CalibrationError("voxel_scale_probe world AABB must have positive extent")
    return {
        "status": "capture_payload_validated_for_review",
        "source_engine_build_recorded": True,
        "fixture_markers_match": True,
        "required_shapes_present": sorted(REQUIRED_SHAPES),
        "voxel_scale_m_observed": float(scale),
        "voxel_size_observed": [int(v) for v in size],
        "world_transform_approved": False,
        "spawn_approved": False,
        "note": "Payload validation is not proof of capture authenticity. Manual source-engine review and map-specific calibration are still required."
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = validate_capture(json.loads(args.capture.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, CalibrationError) as exc:
        report = {"status": "rejected", "error": str(exc), "world_transform_approved": False, "spawn_approved": False}
        code = 2
    else:
        code = 0
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    raise SystemExit(code)

if __name__ == "__main__":
    main()
