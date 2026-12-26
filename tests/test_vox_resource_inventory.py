#!/usr/bin/env python3
import struct
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from vox_resource_inventory import inventory_vox_resources


def s(value):
    raw = value.encode("utf-8")
    return struct.pack("<i", len(raw)) + raw


def d(values):
    out = struct.pack("<i", len(values))
    for k, v in values.items():
        out += s(k) + s(v)
    return out


def chunk(name, content=b"", children=b""):
    return name.encode("ascii") + struct.pack("<II", len(content), len(children)) + content + children


def fixture_vox():
    size = chunk("SIZE", struct.pack("<III", 4, 5, 6))
    xyzi = chunk("XYZI", struct.pack("<I", 2) + bytes((1, 2, 3, 1, 2, 3, 4, 2)))
    palette = bytearray(1024)
    palette[:8] = bytes((255, 0, 0, 255, 0, 255, 0, 255))
    root = struct.pack("<i", 0) + d({"_name": "root"}) + struct.pack("<iiii", 1, -1, -1, 1) + d({"_t": "2 0 0", "_r": "4"})
    shape = struct.pack("<i", 1) + d({"_name": "shape"}) + struct.pack("<i", 1) + struct.pack("<i", 0) + d({})
    children = size + xyzi + chunk("RGBA", bytes(palette)) + chunk("nTRN", root) + chunk("nSHP", shape)
    return b"VOX " + struct.pack("<I", 150) + b"MAIN" + struct.pack("<II", 0, len(children)) + children


class VoxResourceInventoryTests(unittest.TestCase):
    def test_inventories_unique_referenced_vox_and_preserves_raw_transform_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "MOD").mkdir()
            (root / "MOD" / "asset.vox").write_bytes(fixture_vox())
            graph = {
                "entrypoint": "main.xml",
                "reachable_xml_count": 1,
                "sources": [{
                    "source_file": "main.xml",
                    "references": [
                        {"element": "vox", "attribute": "file", "requested": "MOD/asset.vox", "status": "present", "resolved": "MOD/asset.vox"},
                        {"element": "vox", "attribute": "file", "requested": "MOD/ASSET.VOX", "status": "case_mismatch", "resolved": "MOD/asset.vox"},
                        {"element": "vox", "attribute": "file", "requested": "MOD/missing.vox", "status": "missing", "resolved": None},
                    ],
                }],
            }
            report = inventory_vox_resources(root, graph)
            self.assertEqual(report["unique_vox_resource_count"], 1)
            self.assertEqual(report["xml_vox_reference_count"], 3)
            self.assertEqual(report["unresolved_vox_reference_count"], 1)
            asset = report["assets"][0]
            self.assertEqual(asset["parse_status"], "parsed")
            self.assertEqual(asset["models"][0]["dimensions_voxels"], [4, 5, 6])
            self.assertEqual(asset["models"][0]["occupied_voxels"], 2)
            self.assertFalse(asset["world_transform_approved"])
            self.assertEqual(asset["model_references"][0]["transform_chain"][0]["attributes"]["_t"], "2 0 0")
            self.assertFalse(report["policy"]["playable_map"])

    def test_rejects_resolved_path_escape(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph = {
                "sources": [{
                    "source_file": "main.xml",
                    "references": [
                        {"element": "vox", "attribute": "file", "requested": "evil.vox", "status": "present", "resolved": "../evil.vox"}
                    ],
                }],
            }
            report = inventory_vox_resources(root, graph)
            self.assertEqual(report["unresolved_references"][0]["status"], "unsafe_resolved_path")
            self.assertEqual(report["unique_vox_resource_count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
