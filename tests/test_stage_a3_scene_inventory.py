#!/usr/bin/env python3
"""Regression test for raw scene hierarchy emitted by the archive audit; no world-space guesses."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from stage_a3_audit import audit


class SceneInventoryAuditTest(unittest.TestCase):
    def test_archive_audit_emits_raw_hierarchy_without_world_transform_guess(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "tiny-map.zip"
            output = root / "reports"
            xml = """<?xml version="1.0"?>
<scene>
  <group name="outer" pos="1 2 3" rot="0 45 0" scale="1 1 1">
    <vox file="MOD/vox/test.vox" pos="4 5 6" rot="0 0 90" />
  </group>
  <spawnpoint name="candidate" pos="7 8 9" rot="0 180 0" />
  <terrain 2_Dirt="0.5" />
</scene>
"""
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("MOD/main1.xml", xml)
                z.writestr("MOD/vox/test.vox", b"not-a-real-vox; inventory only")
            result = audit(archive, "test-map", "Test Map", output)
            self.assertEqual(result["scene_transform_count"], 2)
            self.assertFalse(result["world_transforms_approved"])
            vox = next(n for n in result["scene_transform_nodes"] if n["element"] == "vox")
            self.assertEqual(vox["local_transform_raw"]["pos"], "4 5 6")
            self.assertEqual(vox["ancestor_chain_raw"][0]["transform"]["pos"], "1 2 3")
            self.assertIsNone(vox["composed_transform"])
            spawn = next(n for n in result["scene_transform_nodes"] if n["element"] == "spawnpoint")
            self.assertEqual(spawn["local_transform_raw"]["pos"], "7 8 9")
            report_path = output / "test-map-scene-transforms.json"
            saved = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["node_count"], 2)
            self.assertFalse(saved["world_transforms_approved"])


if __name__ == "__main__":
    unittest.main()
