import hashlib,json,re,unittest
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
class Combined33Tests(unittest.TestCase):
    def test_profiles(self):
        m=json.loads((ROOT/'compatibility/combined33.json').read_text())
        self.assertEqual(len(m['games']),923)
        self.assertEqual(len({g['id'] for g in m['games']}),923)
        self.assertEqual(hashlib.sha256((ROOT/'src/hbmame/includes/neogeo.h').read_bytes()).hexdigest(),m['neo_header_sha256'])
        listed=defaultdict(list);section=''
        for l in (ROOT/'src/hbmame/hbmame.lst').read_text().splitlines():
            if l.startswith('@source:'):section=l[8:].strip()
            elif section and (match:=re.match(r'^\s*([a-z0-9_]+)\s*(?://.*)?$',l)):listed[match[1]].append(section)
        for g in m['games']:
            n=g['id'];src=ROOT/g['source_file']
            with self.subTest(game=n):
                self.assertEqual(listed[n],[g['section']])
                if g['parent']:self.assertIn(g['parent'],listed)
                if g['mode']=='activate':
                    self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(),g['source_sha256'])
                else:
                    inc=ROOT/g['generated_file']
                    self.assertIn('#include "'+inc.name+'"',src.read_text())
                    pattern=r'(?m)^ROM_START\( '+re.escape(n)+r' \)\n[\s\S]*?^ROM_END\n^GAME\([^\n]*\)\n'
                    block=re.findall(pattern,inc.read_text())
                    self.assertEqual(len(block),1)
                    self.assertEqual(hashlib.sha256(block[0].encode()).hexdigest(),g['definition_sha256'])
                    self.assertIn(', '+g['parent']+',',block[0].splitlines()[-1])
