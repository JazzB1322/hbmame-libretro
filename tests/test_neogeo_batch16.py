"""Validate all permanently imported build-16 definitions and registration sections."""
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "compatibility/neogeo-batch16.json"


class NeoGeoBatch16Tests(unittest.TestCase):
    def test_registered_batch(self):
        m = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(m["schema_version"], 1)
        self.assertEqual(m["source_build"], 16)
        self.assertEqual(len(m["games"]), 174)
        self.assertEqual(len({g["id"] for g in m["games"]}), 174)
        sections = {}
        for section in (ROOT / "src/hbmame/hbmame.lst").read_text().split("@source:")[1:]:
            name, _, body = section.partition("\n")
            for n in re.findall(r"(?m)^([a-z0-9_]+)(?:\s|$)", body):
                sections.setdefault(n, []).append(name.strip())
        sources = {}
        for src in {g["source"] for g in m["games"]}:
            sources[src] = (ROOT / src).read_text(encoding="utf-8")
        for g in m["games"]:
            n = g["id"]
            with self.subTest(game=n):
                self.assertIn(g["android_status"], ("user-tested", "compiled-untested"))
                self.assertEqual(sections.get(n), [Path(g["source"]).name])
                source = sources[g["source"]]
                pattern = r"^ROM_START\( " + re.escape(n) + r" \)\n.*?^ROM_END\n^GAME\(.*?\)\n"
                matches = re.findall(pattern, source, re.M | re.S)
                self.assertEqual(len(matches), 1)
                self.assertEqual(hashlib.sha256(matches[0].encode()).hexdigest(), g["definition_sha256"])
                self.assertRegex(matches[0], r"GAME\( \d+, " + re.escape(n) + ", " + re.escape(g["parent"]) + ",")
        self.assertEqual(sum(g["android_status"] == "user-tested" for g in m["games"]), 12)
