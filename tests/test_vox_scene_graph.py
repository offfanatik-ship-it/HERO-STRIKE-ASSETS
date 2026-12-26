#!/usr/bin/env python3
"""Synthetic binary VOX tests: validate model records and hierarchy without guessing transforms."""
import struct
import unittest
import io
import trimesh
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from vox_mesh import (parse_vox_scene_graph, vox_models_to_scenes,
                      decode_vox_rotation, decode_vox_transform, compose_vox_transform_chain)

def vox_string(value):
    data = value.encode("utf-8")
    return struct.pack("<i", len(data)) + data

def vox_dict(values):
    out = struct.pack("<i", len(values))
    for key, value in values.items():
        out += vox_string(key) + vox_string(value)
    return out

def chunk(name, content=b"", children=b""):
    return name.encode("ascii") + struct.pack("<II", len(content), len(children)) + content + children

def build_vox(out_of_bounds=False):
    dims = (4, 5, 6)
    xyz = (4, 0, 0, 1) if out_of_bounds else (1, 2, 3, 1)
    size = chunk("SIZE", struct.pack("<III", *dims))
    xyzi = chunk("XYZI", struct.pack("<I", 1) + bytes(xyz))
    ntrn_root = struct.pack("<i", 0) + vox_dict({"_name": "root"}) + struct.pack("<iiii", 1, -1, -1, 1) + vox_dict({"_t": "10 0 0", "_r": "4"})
    ngrp = struct.pack("<i", 1) + vox_dict({"_name": "group"}) + struct.pack("<ii", 1, 2)
    ntrn_child = struct.pack("<i", 2) + vox_dict({"_name": "building"}) + struct.pack("<iiii", 3, -1, -1, 1) + vox_dict({"_t": "0 20 0", "_r": "17"})
    nshp = struct.pack("<i", 3) + vox_dict({}) + struct.pack("<i", 1) + struct.pack("<i", 0) + vox_dict({})
    palette = bytearray(1024)
    palette[0:4] = bytes((255, 0, 0, 255))
    children = size + xyzi + chunk("RGBA", bytes(palette)) + chunk("nTRN", ntrn_root) + chunk("nGRP", ngrp) + chunk("nTRN", ntrn_child) + chunk("nSHP", nshp)
    return b"VOX " + struct.pack("<I", 150) + b"MAIN" + struct.pack("<II", 0, len(children)) + children

class VoxSceneGraphTests(unittest.TestCase):
    def test_reads_model_and_nested_node_chain_without_applying_transforms(self):
        report = parse_vox_scene_graph(build_vox())
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["models"][0]["size"], [4, 5, 6])
        self.assertEqual(report["models"][0]["voxel_count"], 1)
        self.assertEqual(report["scene_graph"]["roots"], [0])
        self.assertTrue(report["scene_graph"]["hierarchy_valid"])
        self.assertEqual(report["scene_graph"]["cycle_count"], 0)
        model = report["model_nodes"][0]
        self.assertEqual(model["model_id"], 0)
        self.assertEqual(model["object_name"], "building")
        self.assertEqual([x["node_id"] for x in model["transform_chain"]], [2, 1, 0])
        self.assertEqual(model["transform_chain"][0]["frames"][0]["_t"], "0 20 0")
        self.assertEqual(model["transform_candidate"]["matrix_column_vector_raw_vox_axes"][0][3], 10.0)
        self.assertEqual(model["transform_candidate"]["matrix_column_vector_raw_vox_axes"][1][3], 20.0)
        self.assertEqual(model["transform_candidate"]["pivot_status"], "unresolved_requires_source_engine_calibration")
        self.assertIn("no translation, rotation", report["transform_policy"])


    def test_builds_raw_local_geometry_and_preserves_unapplied_transform_chain(self):
        models = vox_models_to_scenes(build_vox(), "fixture.vox")
        self.assertEqual(len(models), 1)
        row = models[0]
        self.assertEqual(row["object_name"], "building")
        self.assertEqual(row["metadata"]["occupied_voxels"], 1)
        self.assertEqual(row["metadata"]["triangles"], 12)
        self.assertFalse(row["metadata"]["world_transform_approved"])
        self.assertEqual(row["transform_chain_raw"][0]["frames"][0]["_t"], "0 20 0")
        self.assertIsNotNone(row["metadata"]["transform_candidate_raw_vox_axes"])
        self.assertIn("no translation, rotation", row["metadata"]["transform_policy"])
        self.assertEqual(len(row["scene"].geometry), 1)
        glb_bytes = row["scene"].export(file_type="glb")
        self.assertTrue(glb_bytes.startswith(b"glTF"))
        loaded = trimesh.load(io.BytesIO(glb_bytes), file_type="glb", force="scene")
        self.assertEqual(len(loaded.geometry), 1)
        self.assertEqual(sum(len(mesh.faces) for mesh in loaded.geometry.values()), 12)


    def test_decodes_magica_voxel_rotation_examples(self):
        # Examples from ephtracy's MagicaVoxel VOX extension specification.
        self.assertEqual(decode_vox_rotation("105").tolist(),
                         [[0, 1, 0], [0, 0, -1], [-1, 0, 0]])
        self.assertEqual(decode_vox_rotation("17").tolist(),
                         [[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        with self.assertRaises(ValueError):
            decode_vox_rotation("128")
        with self.assertRaises(ValueError):
            decode_vox_rotation("5")

    def test_composes_child_to_root_chain_with_column_vectors(self):
        chain = [
            {"node_id": 2, "kind": "nTRN", "attributes": {},
             "frames": [{"_t": "1 0 0"}]},
            {"node_id": 0, "kind": "nTRN", "attributes": {},
             "frames": [{"_r": "17"}]},
        ]
        result = compose_vox_transform_chain(chain)
        matrix = result["matrix_column_vector_raw_vox_axes"]
        self.assertEqual(matrix[0][3], 0.0)
        self.assertEqual(matrix[1][3], 1.0)
        self.assertEqual(matrix[2][3], 0.0)
        self.assertEqual(result["pivot_status"], "unresolved_requires_source_engine_calibration")

    def test_rejects_animated_transform_chain_without_frame_selection(self):
        chain = [{"node_id": 8, "kind": "nTRN", "attributes": {},
                  "frames": [{"_t": "0 0 0"}, {"_t": "1 0 0"}]}]
        with self.assertRaises(ValueError):
            compose_vox_transform_chain(chain)


    def test_decodes_translation_and_defaults_to_identity(self):
        result = decode_vox_transform({"_t": "12 -3 8"})
        self.assertEqual(result["rotation_3x3"], [[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        self.assertEqual(result["translation_raw_vox_units"], [12.0, -3.0, 8.0])
        self.assertEqual(result["pivot_status"], "unresolved_requires_source_engine_calibration")
        base_pose = decode_vox_transform({"_frm_r": "17", "_frm_t": "2 4 6"})
        self.assertEqual(base_pose["rotation_3x3"], [[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        self.assertEqual(base_pose["translation_raw_vox_units"], [2.0, 4.0, 6.0])
        with self.assertRaises(ValueError):
            decode_vox_transform({"_t": "1 2"})

    def test_candidate_transform_is_metadata_only_not_baked_into_local_mesh(self):
        models = vox_models_to_scenes(build_vox(), "fixture.vox")
        vertices = next(iter(models[0]["scene"].geometry.values())).vertices.copy()
        candidate = models[0]["metadata"]["transform_candidate_raw_vox_axes"]
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate["axis_conversion_status"], "not_applied")
        after = next(iter(models[0]["scene"].geometry.values())).vertices
        self.assertTrue((vertices == after).all())

    def test_out_of_bounds_voxel_is_reported(self):
        report = parse_vox_scene_graph(build_vox(out_of_bounds=True))
        self.assertTrue(any("outside SIZE dimensions" in error for error in report["errors"]))

if __name__ == "__main__":
    unittest.main(verbosity=2)
