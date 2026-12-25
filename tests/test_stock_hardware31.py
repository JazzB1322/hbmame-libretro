"""Verify stock batch registration, immutable source and parent closure."""
import hashlib,json,re,unittest
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
class StockHardware31Tests(unittest.TestCase):
    def test_stock_manifest(self):
        m=json.loads((ROOT/'compatibility/stock-hardware31.json').read_text())
        self.assertEqual(len(m['games']),2581)
        self.assertEqual(len(m['roots']),438)
        self.assertEqual(len(m['new_mame_cpp']),597)
        self.assertEqual(len({g['id'] for g in m['games']}),2581)
        listed=defaultdict(list);section=''
        for l in (ROOT/'src/hbmame/hbmame.lst').read_text().splitlines():
            if l.startswith('@source:'):section=l.split(':',1)[1].strip()
            elif section and (match:=re.match(r'^\s*([a-z0-9_]+)\s*(?://.*)?$',l)):listed[match[1]].append(section)
        texts={}
        for f,h in m['new_mame_cpp'].items():
            self.assertEqual(hashlib.sha256((ROOT/f).read_bytes()).hexdigest(),h,f)
        for g in m['games']:
            n=g['id'];f=g['source_file']
            with self.subTest(game=n):
                self.assertEqual(listed[n],[g['section']])
                if g['parent']:self.assertIn(g['parent'],listed)
                self.assertIn(f,m['roots'])
                if f not in texts:texts[f]=(ROOT/f).read_text()
                self.assertRegex(texts[f],r'\bROM_START\s*\(\s*'+re.escape(n)+r'\s*\)')
                self.assertRegex(texts[f],r'\bGAME(?:L)?\s*\(\s*[^,]+,\s*'+re.escape(n)+r'\s*,')
