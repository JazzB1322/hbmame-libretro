"""Check native CPS3 source and registration metadata (runtime tested separately)."""
import unittest, json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class CPS3NativeTests(unittest.TestCase):
    def test_exact_aliases(self):
        manifest=json.loads((ROOT/'compatibility/cps3-native.json').read_text())
        source=(ROOT/'src/emu/romload.cpp').read_text()
        block=source.split('// PSArcade merged CPS3 archives',1)[1].split('// update counters',1)[0]
        self.assertEqual(dict(re.findall(r'parent == "([a-z0-9]+)"\) alias = "([a-z0-9]+)"',block)),manifest['aliases'])
        for guard in ('filerr && !from_list && has_crc','HASH_TYPES_ALL','FLAG_NO_DUMP','candidate->size() == romsize','expected == candidate->hashes(expected.hash_types())','!candidate->seek(0, SEEK_SET)','filerr.clear()'):
            self.assertIn(guard,block)
    def test_native_cd_parents(self):
        data=json.loads((ROOT/'compatibility/cps3-native.json').read_text())
        stock=(ROOT/'src/mame/capcom/cps3.cpp').read_text()
        section=(ROOT/'src/hbmame/hbmame.lst').read_text().split('@source:cps3.cpp\n')[1].split('@source:')[0]
        for name,entry in data['cd_parents'].items():
            self.assertEqual(len(re.findall(r'(?m)^'+name+r'\s*$',section)),1)
            block=re.search(r'ROM_START\(\s*'+name+r'\s*\)(.*?)ROM_END',stock,re.S)[1]
            for bios in entry['bios']:
                self.assertIn(bios['name'],block)
                self.assertIn(bios['crc'],block)
                self.assertIn(bios['sha1'],block)
            for chd in entry['chd']:
                self.assertIn(chd['name'][:-4],block)
                self.assertIn(chd['sha1'],block)
        self.assertNotIn('jojoba',data['cd_parents'])
