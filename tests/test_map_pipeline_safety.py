#!/usr/bin/env python3
"""Regression tests for the map pipeline's fail-closed conversion and Neon download policy."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
        self.assertTrue(any(len(n.args) == 1 and isinstance(n.args[0], ast.Constant) and n.args[0].value == 3 for n in limits),
                        "download must cap authenticated GET attempts at three")

    def test_source_integrity_is_pinned_before_conversion(self):
        node = function("download")
        source = ast.get_source_segment(SOURCE, node)
        self.assertIn("sha256", source)
        self.assertIn("ContentLength", source)
        self.assertIn("actual_sha != meta[\"sha256\"]", source)
        self.assertIn("written != meta[\"size\"]", source)

    def test_unverified_vox_scene_conversion_fails_closed(self):
        node = function("vox_asset_to_glb")
        raises = [n for n in ast.walk(node) if isinstance(n, ast.Raise)]
        messages = [ast.get_source_segment(SOURCE, n) or "" for n in raises]
        self.assertTrue(any("XML scene placement adapter is not yet validated" in msg for msg in messages),
                        "must refuse to publish geometry with unverified scene transforms")


    def test_stage_a3_audit_download_attempts_are_bounded(self):
        audit_source = (ROOT / "tools" / "stage_a3_audit.py").read_text(encoding="utf-8")
        audit_tree = ast.parse(audit_source)
        main_node = next(n for n in audit_tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        main_source = ast.get_source_segment(audit_source, main_node)
        self.assertIn("for attempt in range(3):", main_source)
        self.assertIn("if attempt<2:", main_source)
        self.assertIn("if throttled:", main_source)
        self.assertIn("did not issue a public GET", main_source)
\n    def test_converter_does_not_claim_manifest_or_upload_on_failed_scene(self):
        node = function("convert")
        calls = [n.func.id for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
        self.assertIn("vox_asset_to_glb", calls)
        self.assertNotIn("upload", calls)

if __name__ == "__main__":
    unittest.main(verbosity=2)
