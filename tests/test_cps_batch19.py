"""CPS batch registration and source integrity regression checks."""
import json, hashlib, re, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class CPSBatch19Tests(unittest.TestCase):
    def test_cps_batch(self):
        manifest=json.loads((ROOT/'compatibility/cps-batch19.json').read_text())
        games=manifest['games']
        self.assertEqual(len(games),650)
        self.assertEqual(len({g['id'] for g in games}),len(games))
        sections={}
        for section in (ROOT/'src/hbmame/hbmame.lst').read_text().split('@source:')[1:]:
            name,_,body=section.partition('\n')
            for n in re.findall(r'(?m)^\s*([a-z0-9_]+)\b',body):
                sections.setdefault(n,[]).append(name.strip())
        sources={p:(ROOT/p).read_text() for p in {g['source_file'] for g in games}}
        for g in games:
            n=g['id']
            with self.subTest(game=n):
                self.assertEqual(sections.get(n),[g['family']+'.cpp'])
                if g['parent']:
                    self.assertIn(g['parent'],sections)
                s=sources[g['source_file']]
                self.assertEqual(len(re.findall(r'(?m)^\s*ROM_START\s*\(\s*'+re.escape(n)+r'\s*\)',s)),1)
                self.assertEqual(len(re.findall(r'(?m)^\s*GAME\s*\(\s*[^,]+,\s*'+re.escape(n)+r'\s*,',s)),1)
                if g['mode']!='activate':
                    m=re.search(r'(?m)^ROM_START\( '+re.escape(n)+r' \)\n[\s\S]*?^ROM_END\n^GAME\([^\n]*\)\n',s)
                    self.assertIsNotNone(m)
                    self.assertEqual(hashlib.sha256(m[0].encode()).hexdigest(),g['definition_sha256'])
                    self.assertIn(', '+g['parent']+',',m[0].splitlines()[-1])
                    owner=ROOT/'src/hbmame/drivers'/ (g['family']+'.cpp')
                    self.assertIn('#include "'+Path(g['source_file']).name+'"',owner.read_text())
