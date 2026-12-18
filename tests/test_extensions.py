import copy
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("enhanced_extensions", ROOT / "tools/enhanced_extensions.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for f in (mod.CPP, mod.LST):
            (self.root / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, self.root / f)
        pilot = self.root / "extensions/psarcade/manifest.json"
        pilot.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "tests/fixtures/pilot.json", pilot)
        self.manifest = self.root / "extensions/community/manifest.json"
        self.manifest.parent.mkdir(parents=True)
        self.manifest.write_text(json.dumps({"schema_version": 1, "module": "community", "description": "Test module", "games": []}))
        # Use immutable test metadata, not the growing live extension library.
        baseline, _ = mod.render(self.root)
        for path, value in baseline.items():
            path.write_text(value)
        self.baseline = baseline
        self.game = copy.deepcopy(json.loads(pilot.read_text())["games"][0])
        self.game.update(id="mslugx_test", title="Test definition", status="untested")

    def add_game(self, game):
        value = json.loads(self.manifest.read_text())
        value["games"].append(game)
        self.manifest.write_text(json.dumps(value))

    def test_idempotent(self):
        files, report = mod.render(self.root)
        self.assertEqual(len(report), 5)
        self.assertTrue(all(p.read_text() == value for p, value in files.items()))

    def test_empty_module_selection_preserves_upstream(self):
        files, report = mod.render(self.root, [])
        self.assertFalse(report)
        self.assertNotIn("ROM_START( mslugxhc16 )", files[self.root / mod.CPP])
        self.assertIn("ROM_START( mslugxz62 )", files[self.root / mod.CPP])
        for path, value in files.items():
            path.write_text(value)
        again, _ = mod.render(self.root)
        self.assertEqual(again, self.baseline)

    def test_community_add(self):
        self.add_game(self.game)
        files, report = mod.render(self.root)
        self.assertEqual(len(report), 6)
        self.assertIn("ROM_START( mslugx_test )", files[self.root / mod.CPP])
        self.assertIn("\nmslugx_test\n", files[self.root / mod.LST])
        self.assertIn("GAME( 2014, mslugx_test,", files[self.root / mod.CPP])

    def test_duplicate(self):
        self.game["id"] = "mslugxhc16"
        self.add_game(self.game)
        with self.assertRaisesRegex(ValueError, "Duplicate extension"):
            mod.render(self.root)

    def test_collision_with_upstream(self):
        self.game["id"] = "mslugxz62"
        self.add_game(self.game)
        with self.assertRaisesRegex(ValueError, "already registered"):
            mod.render(self.root)

    def test_bad_sha1(self):
        self.game["rom_overrides"][0]["sha1"] = "abc"
        self.add_game(self.game)
        with self.assertRaisesRegex(ValueError, "Invalid SHA1"):
            mod.render(self.root)

    def test_bad_size(self):
        self.game["rom_overrides"][0]["size"] += 1
        self.add_game(self.game)
        with self.assertRaisesRegex(ValueError, "Incorrect ROM size"):
            mod.render(self.root)

    def test_template_drift(self):
        p = self.root / mod.CPP
        p.write_text(p.read_text().replace('ROM_START( mslugxz62 )\n', 'ROM_START( mslugxz62 )\n// changed\n'))
        with self.assertRaisesRegex(ValueError, "Template changed"):
            mod.render(self.root)

    def test_launchers(self):
        _, report = mod.render(self.root)
        folder = self.root / "launchers"
        mod.write_launchers(folder, report)
        self.assertEqual(len(list(folder.glob("*.zip"))), 5)
        p = folder / "mslugxhc16.zip"
        self.assertEqual(p.stat().st_size, 22)
        p.write_bytes(b"not a zip")
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            mod.write_launchers(folder, report)
        self.assertEqual(p.read_bytes(), b"not a zip")

if __name__ == "__main__":
    unittest.main()
