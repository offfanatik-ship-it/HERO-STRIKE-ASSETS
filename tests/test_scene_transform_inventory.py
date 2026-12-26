#!/usr/bin/env python3
"""Unit tests for raw scene hierarchy inventory and malformed numeric XML attributes."""
import json
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from scene_transform_inventory import inspect_xml

class SceneTransformInventoryTests(unittest.TestCase):
    def test_numeric_leading_attributes_and_nested_raw_transforms(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "ffa_widestreet.xml"
            source.write_text(
                '<scene><group pos="1 2 3" rot="0 90 0" scale="1 1 1">'
                '<vox file="MOD/terrain.vox" 2_Dirt="grass" />'
                '<group pos="4 5 6"><spawnpoint pos="7 8 9" rot="0 0 0" /></group>'
                '</group></scene>', encoding="utf-8")
            report = inspect_xml(source, root)
            nodes = report["geometry_and_spawn_nodes"]
            self.assertEqual(len(nodes), 2)
            vox = nodes[0]
            self.assertEqual(vox["resource_attributes"]["file"], "MOD/terrain.vox")
            self.assertEqual(vox["ancestor_chain_raw"][0]["transform"]["pos"], "1 2 3")
            self.assertEqual(vox["ancestor_chain_raw"][0]["transform"]["rot"], "0 90 0")
            self.assertEqual(vox["ancestor_chain_raw"][0]["transform"]["scale"], "1 1 1")
            self.assertEqual(vox["ancestor_chain_raw"][-1]["tag"], "vox")
            spawn = nodes[1]
            self.assertEqual(spawn["local_transform_raw"]["pos"], "7 8 9")
            self.assertEqual(spawn["ancestor_chain_raw"][-2]["transform"]["pos"], "4 5 6")
            self.assertTrue(report["sanitized_attribute_names"])
            self.assertIsNone(spawn["composed_transform"])
            self.assertEqual(spawn["world_transform_status"], "requires_exact_source_engine_calibration")

    def test_quoted_text_and_comments_are_not_rewritten(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "scene.xml"
            source.write_text(
                '<scene><!-- <vox 2_fake="x"/> -->'
                '<vox name="literal 2_fake=word" 2_Dirt="grass" />'
                '</scene>', encoding="utf-8")
            report = inspect_xml(source, root)
            self.assertEqual(report["geometry_and_spawn_nodes"][0]["name"], "literal 2_fake=word")
            self.assertIn("2_Dirt", list(report["sanitized_attribute_names"].values()))

if __name__ == "__main__":
    unittest.main(verbosity=2)
