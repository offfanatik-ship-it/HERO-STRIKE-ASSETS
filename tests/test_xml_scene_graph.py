#!/usr/bin/env python3
"""Tests for literal XML dependency closure, case handling, and safe path rules."""
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from xml_scene_graph import resolve_xml_graph


class XmlSceneGraphTests(unittest.TestCase):
    def test_resolves_nested_xml_vox_and_case_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "main.xml").write_text(
                '<scene><instance file="MOD/Prefabs/door.xml"/>'
                '<vox file="MOD/Models/ground.vox"/></scene>', encoding="utf-8")
            (root / "MOD/Prefabs").mkdir(parents=True)
            (root / "MOD/Prefabs/door.xml").write_text(
                '<scene><vox file="MOD/models/Wall.VOX"/></scene>', encoding="utf-8")
            (root / "MOD/Models").mkdir(parents=True)
            (root / "MOD/Models/ground.vox").write_bytes(b"vox")
            (root / "MOD/Models/wall.vox").write_bytes(b"vox")
            report = resolve_xml_graph(root, "main.xml")
            self.assertEqual(report["reachable_xml_count"], 2)
            self.assertEqual(report["dependency_status_counts"]["present"], 2)
            self.assertEqual(report["dependency_status_counts"]["case_mismatch"], 1)
            self.assertEqual(report["cycles"], [])
            self.assertFalse(report["policy"]["lua_evaluated"])

    def test_detects_missing_builtin_and_cycle_without_following_external_paths(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "main.xml").write_text(
                '<scene><instance file="next.xml"/>'
                '<vox file="MOD/missing.vox"/>'
                '<vox file="BUILT-IN:terrain.vox"/>'
                '<script file="https://example.invalid/a.lua"/></scene>', encoding="utf-8")
            (root / "next.xml").write_text(
                '<scene><instance file="main.xml"/></scene>', encoding="utf-8")
            report = resolve_xml_graph(root, "main.xml")
            self.assertEqual(report["reachable_xml_count"], 2)
            self.assertEqual(len(report["cycles"]), 1)
            self.assertEqual(report["dependency_status_counts"]["missing"], 1)
            self.assertEqual(report["dependency_status_counts"]["builtin_unavailable"], 1)
            self.assertEqual(report["dependency_status_counts"]["absolute_external_unresolved"], 1)

    def test_rejects_parent_traversal_and_reports_ambiguous_casefold(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "main.xml").write_text(
                '<scene><vox file="../outside.vox"/><vox file="A.vox"/></scene>',
                encoding="utf-8")
            (root / "A.vox").write_bytes(b"a")
            (root / "a.VOX").write_bytes(b"b")
            report = resolve_xml_graph(root, "main.xml")
            statuses = [r["status"] for r in report["sources"][0]["references"]]
            self.assertIn("unsafe_or_unresolved_path", statuses)
            self.assertIn("ambiguous_casefold_match", statuses)


if __name__ == "__main__":
    unittest.main(verbosity=2)
