#!/usr/bin/env python3
import copy
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from calibration_gate import validate_capture, CalibrationError

def valid_capture():
    transform = {"position_m": [0, 0, 0], "rotation_quaternion_xyzw": [0, 0, 0, 1]}
    return {
        "schema_version": 1,
        "source_engine": {"name": "Teardown", "version": "1.6.0", "build_id": "test-build-record"},
        "capture": {"method": "teardown_lua_api", "captured_at_utc": "2026-12-26T12:00:00Z", "calibration_scene_sha256": "a" * 64},
        "markers": {
            "origin": {"world_position_m": [0, 0, 0]},
            "x_axis_3m": {"world_position_m": [3, 0, 0]},
            "y_axis_5m": {"world_position_m": [0, 5, 0]},
            "z_axis_7m": {"world_position_m": [0, 0, 7]},
        },
        "shapes": {
            "root": {"local_transform": copy.deepcopy(transform), "world_transform": copy.deepcopy(transform)},
            "nested_group": {"local_transform": copy.deepcopy(transform), "world_transform": copy.deepcopy(transform)},
            "nested_shape": {"local_transform": copy.deepcopy(transform), "world_transform": copy.deepcopy(transform)},
            "voxel_scale_probe": {
                "local_transform": copy.deepcopy(transform), "world_transform": copy.deepcopy(transform),
                "size_voxels": [4, 5, 6], "voxel_scale_m": 0.1,
                "bounds_min_world_m": [-0.2, -0.25, -0.3], "bounds_max_world_m": [0.2, 0.25, 0.3],
            },
        },
    }

class CalibrationGateTests(unittest.TestCase):
    def test_valid_capture_is_only_approved_for_review(self):
        report = validate_capture(valid_capture())
        self.assertEqual(report["status"], "capture_payload_validated_for_review")
        self.assertFalse(report["world_transform_approved"])
        self.assertFalse(report["spawn_approved"])
        self.assertEqual(report["voxel_scale_m_observed"], 0.1)

    def test_rejects_missing_exact_engine_build(self):
        data = valid_capture()
        data["source_engine"]["build_id"] = "unknown"
        with self.assertRaises(CalibrationError):
            validate_capture(data)

    def test_rejects_marker_axis_or_scale_mismatch(self):
        data = valid_capture()
        data["markers"]["x_axis_3m"]["world_position_m"] = [0, 3, 0]
        with self.assertRaises(CalibrationError):
            validate_capture(data)

    def test_rejects_missing_nested_transform(self):
        data = valid_capture()
        del data["shapes"]["nested_shape"]["world_transform"]
        with self.assertRaises(CalibrationError):
            validate_capture(data)

    def test_rejects_non_normalized_quaternion(self):
        data = valid_capture()
        data["shapes"]["root"]["local_transform"]["rotation_quaternion_xyzw"] = [0, 0, 0, 2]
        with self.assertRaises(CalibrationError):
            validate_capture(data)

    def test_rejects_invalid_voxel_size_and_aabb(self):
        data = valid_capture()
        data["shapes"]["voxel_scale_probe"]["voxel_scale_m"] = 0
        with self.assertRaises(CalibrationError):
            validate_capture(data)
        data = valid_capture()
        data["shapes"]["voxel_scale_probe"]["bounds_max_world_m"] = [-1, -1, -1]
        with self.assertRaises(CalibrationError):
            validate_capture(data)

if __name__ == "__main__":
    unittest.main(verbosity=2)
