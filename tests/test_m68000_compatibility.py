import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "m68000_compatibility", ROOT / "tools/m68000_compatibility.py")
COMPAT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPAT)


class CompatibilityPolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for path in (COMPAT.MANIFEST, COMPAT.HEADER, Path("extensions/test/manifest.json")):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        self.extensions = self.root / "extensions/test/manifest.json"
        self.extensions.write_text(json.dumps({"games": [
            {"id": "example1", "profile": "mslugx-v1", "parent": "mslugx"},
            {"id": "example2", "profile": "mslugx-v1", "parent": "mslugx"},
            {"id": "other", "profile": "future-v1", "parent": "other"}
        ]}), encoding="utf-8")

    def manifest(self, ids, profile=COMPAT.PROFILE):
        (self.root / COMPAT.MANIFEST).write_text(json.dumps({
            "schema_version": 1, "profiles": {profile: {"games": ids}}
        }), encoding="utf-8")

    def test_round_trip_and_strict_default(self):
        self.manifest(["example2", "example1"])
        self.assertEqual(COMPAT.run(self.root, write=True), ["example1", "example2"])
        self.assertEqual(COMPAT.run(self.root), ["example1", "example2"])
        header = (self.root / COMPAT.HEADER).read_text()
        self.assertIn('game == "example1"', header)
        self.assertNotIn('game == "mslugx"', header)

    def test_empty_policy(self):
        self.manifest([])
        COMPAT.run(self.root, write=True)
        self.assertIn("return false;", (self.root / COMPAT.HEADER).read_text())

    def test_unknown_game_and_stock_parent(self):
        for name in ("unknown", "mslugx"):
            self.manifest([name])
            with self.assertRaisesRegex(ValueError, "registered extensions"):
                COMPAT.validated_ids(self.root)

    def test_duplicates(self):
        self.manifest(["example1", "example1"])
        with self.assertRaisesRegex(ValueError, "Duplicate compatibility"):
            COMPAT.validated_ids(self.root)

    def test_duplicate_json_keys(self):
        (self.root / COMPAT.MANIFEST).write_text(
            '{"schema_version":1,"schema_version":1,"profiles":{}}')
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            COMPAT.validated_ids(self.root)

    def test_wrong_hardware_profile(self):
        self.manifest(["other"])
        with self.assertRaisesRegex(ValueError, "Unsupported extension hardware"):
            COMPAT.validated_ids(self.root)

    def test_unknown_profile(self):
        self.manifest(["example1"], "unsupported")
        with self.assertRaisesRegex(ValueError, "Unknown or missing"):
            COMPAT.validated_ids(self.root)

    def test_invalid_game_id(self):
        self.manifest(['bad"name'])
        with self.assertRaisesRegex(ValueError, "Invalid game ID"):
            COMPAT.validated_ids(self.root)

    def test_stale_generated_header(self):
        self.manifest(["example1"])
        COMPAT.run(self.root, write=True)
        self.manifest(["example2"])
        with self.assertRaisesRegex(ValueError, "stale"):
            COMPAT.run(self.root)


if __name__ == "__main__":
    unittest.main()
