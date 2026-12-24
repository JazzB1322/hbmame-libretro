"""Existing registration batch: source definition and parent closure checks."""
from pathlib import Path
import hashlib,json,re,unittest,collections
ROOT=Path(__file__).resolve().parents[1]
class GlobalActivationTests(unittest.TestCase):
    def test_existing_driver_batch(self):
        m=json.loads((ROOT/'compatibility/global-mega29.json').read_text())
        self.assertEqual(len(m['games']),1117)
        self.assertEqual(len({v['id'] for v in m['games']}),1117)
        listed=collections.defaultdict(list)
        section=''
        for line in (ROOT/'src/hbmame/hbmame.lst').read_text().splitlines():
            if line.startswith('@source:'):
                section=line.split(':',1)[1].strip()
            elif section and (match:=re.match(r'^\s*([a-z0-9_]+)\s*(?://.*)?$',line)):
                listed[match[1]].append(section)
        sources={}
        for g in m['games']:
            with self.subTest(game=g['id']):
                self.assertEqual(listed[g['id']],[g['section']])
                if g['parent']:
                    self.assertIn(g['parent'],listed)
                file=g['source_file']
                if file not in sources:
                    self.assertEqual(hashlib.sha256((ROOT/file).read_bytes()).hexdigest(),g['source_snapshot_sha256'])
                    sources[file]=(ROOT/file).read_text(errors='replace')
                s=sources[file]
                n=re.escape(g['id'])
                rom=re.findall(r'(?m)\bROM_START\s*\(\s*'+n+r'\s*\)[\s\S]*?^\s*ROM_END\b',s)
                reg=re.findall(r'(?m)\bGAME(?:L)?\s*\(\s*[^,\n]+,\s*'+n+r'\s*,[^\n]*',s)
                self.assertEqual(len(rom),1)
                self.assertEqual(len(reg),1)
                self.assertEqual(hashlib.sha256('\n'.join((rom[0].strip(),reg[0].strip())).encode()).hexdigest(),g['definition_sha256'])
