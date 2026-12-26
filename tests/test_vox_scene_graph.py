#!/usr/bin/env python3
"""Synthetic binary VOX tests: validate model records and hierarchy without guessing transforms."""
import struct
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from vox_mesh import parse_vox_scene_graph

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
    children = size + xyzi + chunk("nTRN", ntrn_root) + chunk("nGRP", ngrp) + chunk("nTRN", ntrn_child) + chunk("nSHP", nshp)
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
        self.assertIn("no translation, rotation", report["transform_policy"])

    def test_out_of_bounds_voxel_is_reported(self):
        report = parse_vox_scene_graph(build_vox(out_of_bounds=True))
        self.assertTrue(any("outside SIZE dimensions" in error for error in report["errors"]))

if __name__ == "__main__":
    unittest.main(verbosity=2)
