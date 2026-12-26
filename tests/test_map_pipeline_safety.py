#!/usr/bin/env python3
"""Regression tests for the map pipeline's fail-closed conversion and Neon download policy."""
import ast
import struct
import unittest
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from map_pipeline import vox_asset_to_glb, build_scene_inventory

def _vox_string(value):
    data = value.encode("utf-8")
    return struct.pack("<i", len(data)) + data

def _vox_dict(values):
    out = struct.pack("<i", len(values))
    for key, value in values.items():
        out += _vox_string(key) + _vox_string(value)
    return out

def _vox_chunk(name, content=b"", children=b""):
    return name.encode("ascii") + struct.pack("<II", len(content), len(children)) + content + children

def build_vox():
    size = _vox_chunk("SIZE", struct.pack("<III", 4, 5, 6))
    xyzi = _vox_chunk("XYZI", struct.pack("<I", 1) + bytes((1, 2, 3, 1)))
    palette = bytearray(1024)
    palette[:4] = bytes((255, 0, 0, 255))
    root = struct.pack("<i", 0) + _vox_dict({"_name": "root"}) + struct.pack("<iiii", 1, -1, -1, 1) + _vox_dict({"_t": "10 0 0", "_r": "4"})
    group = struct.pack("<i", 1) + _vox_dict({"_name": "group"}) + struct.pack("<ii", 1, 2)
    child = struct.pack("<i", 2) + _vox_dict({"_name": "building"}) + struct.pack("<iiii", 3, -1, -1, 1) + _vox_dict({"_t": "0 20 0", "_r": "17"})
    shape = struct.pack("<i", 3) + _vox_dict({}) + struct.pack("<i", 1) + struct.pack("<i", 0) + _vox_dict({})
    children = size + xyzi + _vox_chunk("RGBA", bytes(palette)) + _vox_chunk("nTRN", root) + _vox_chunk("nGRP", group) + _vox_chunk("nTRN", child) + _vox_chunk("nSHP", shape)
    return b"VOX " + struct.pack("<I", 150) + b"MAIN" + struct.pack("<II", 0, len(children)) + children

SOURCE = (ROOT / "tools" / "map_pipeline.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)

def function(name):
    return next(node for node in TREE.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name)

class MapPipelineSafetyTests(unittest.TestCase):
    def test_sdk_internal_retries_are_disabled(self):
        node = function("s3")
        configs = [n for n in ast.walk(node) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "Config"]
        self.assertTrue(configs, "S3 client must use an explicit botocore Config")
        keywords = {kw.arg: kw.value for kw in configs[0].keywords}
        retries = ast.literal_eval(keywords["retries"])
        self.assertEqual(retries.get("total_max_attempts"), 1)
        self.assertNotIn("max_attempts", retries)

    def test_authenticated_attempts_are_bounded(self):
        node = function("download")
        limits = [n for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range"]
        self.assertTrue(any(len(n.args) == 1 and isinstance(n.args[0], ast.Constant) and n.args[0].value == 2 for n in limits),
                        "download must cap authenticated GET attempts at two")

    def test_source_integrity_is_pinned_before_conversion(self):
        node = function("download")
        source = ast.get_source_segment(SOURCE, node)
        self.assertIn("sha256", source)
        self.assertIn("ContentLength", source)
        self.assertIn("actual_sha != meta[\"sha256\"]", source)
        self.assertIn("written != meta[\"size\"]", source)

    def test_vox_conversion_is_explicitly_probe_only(self):
        node = function("vox_asset_to_glb")
        source = ast.get_source_segment(SOURCE, node)
        self.assertIn("vox_models_to_scenes", source)
        self.assertIn('"probe_only": True', source)
        self.assertIn('"world_transform_approved": False', source)
        self.assertIn("Teardown XML placement", source)
        self.assertIn("probe.json", source)


    def test_stage_a3_audit_download_attempts_are_bounded(self):
        audit_source = (ROOT / "tools" / "stage_a3_audit.py").read_text(encoding="utf-8")
        audit_tree = ast.parse(audit_source)
        main_node = next(n for n in audit_tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        main_source = ast.get_source_segment(audit_source, main_node)
        self.assertIn("for attempt in range(2):", main_source)
        self.assertIn("if attempt<1:", main_source)
        self.assertIn("if throttled:", main_source)
        self.assertIn("did not issue a public GET", main_source)


    def test_pipeline_writes_probe_glb_and_probe_report_not_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "synthetic.vox"
            output = root / "probe.glb"
            source.write_bytes(build_vox())
            report = vox_asset_to_glb(source, output)
            self.assertTrue(output.exists())
            self.assertTrue(output.read_bytes().startswith(b"glTF"))
            self.assertTrue((root / "probe.json").exists())
            self.assertTrue(report["probe_only"])
            self.assertFalse(report["world_transform_approved"])
            self.assertFalse((root / "manifest.json").exists())


    def test_pipeline_inventories_all_xml_and_records_rtf_mislabel(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "factory-new-year"
            root.mkdir()
            (root / "main1.xml").write_text('<scene><group pos="1 2 3"><vox file="asset.vox" 2_Dirt="grass"/></group></scene>', encoding="utf-8")
            (root / "broken.xml").write_bytes(b'{\\rtf1}')
            report = build_scene_inventory(root, root / "out" / "scene_inventory.json", "main1.xml")
            self.assertEqual(report["xml_files_found"], 2)
            self.assertEqual(report["xml_files_parsed"], 1)
            self.assertEqual(report["geometry_and_spawn_node_count"], 1)
            self.assertFalse(report["world_transforms_approved"])
            self.assertEqual(report["xml_parse_failures"][0]["classification"], "rtf_mislabeled_as_xml")
            self.assertTrue((root / "out" / "scene_inventory.json").exists())
            self.assertTrue((root / "out" / "xml_dependency_graph.json").exists())

    def test_converter_does_not_claim_manifest_or_upload_on_failed_scene(self):
        node = function("convert")
        calls = [n.func.id for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
        self.assertIn("vox_asset_to_glb", calls)
        self.assertNotIn("upload", calls)

if __name__ == "__main__":
    unittest.main(verbosity=2)
