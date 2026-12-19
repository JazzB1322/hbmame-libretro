"""Offline tests for the conservative DAT importer; no external DAT required."""
import dataclasses
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import dat_importer as d
import enhanced_extensions as ext


def rom(name, region, offset, size, mark='a', bios=''):
    return d.Rom(name, region, offset, size, mark*8, mark*40, bios, 'good', False)


def game():
    return d.Game('mslugxz62', 'Reference', '1999', 'hack', 'mslugx.cpp', 'mslugx', 'mslugx',
                  'good', 'good', False, False, ('m68000','mslugx_prot'), ('0',), True,
                  (rom('250ce.p1','maincpu',0,1048576), rom('250.p2','maincpu',1048576,4194304),
                   rom('250.s1','fixed',0,131072), rom('bios.bin','mainbios',0,131072,'b','euro')), False, False)


class ImporterTests(unittest.TestCase):
    def setUp(self):
        self.ref = game()
        self.new = dataclasses.replace(self.ref, name='mslugx_testdat', title='Test hack', year='2026',
                                      roms=(rom('changed.p1','maincpu',0,1048576,'c'),)+self.ref.roms[1:])

    def test_program_override(self):
        entry, reason = d.profile_game(self.new,self.ref)
        self.assertEqual(entry['rom_overrides'], [dict(replaces='250ce.p1',filename='changed.p1',size=1048576,crc32='c'*8,sha1='c'*40)])
        self.assertEqual(entry['status'],'untested')

    def test_changed_graphics_rejected(self):
        g = dataclasses.replace(self.new, roms=self.new.roms[:2]+(rom('new.s1','fixed',0,131072,'d'),)+self.new.roms[3:])
        self.assertIn('non-program',d.profile_game(g,self.ref)[1])

    def test_wrong_offset_rejected(self):
        g = dataclasses.replace(self.new,roms=(dataclasses.replace(self.new.roms[0],offset=1),)+self.new.roms[1:])
        self.assertIsNone(d.profile_game(g,self.ref)[0])

    def test_wrong_size_rejected(self):
        g = dataclasses.replace(self.new,roms=(dataclasses.replace(self.new.roms[0],size=2097152),)+self.new.roms[1:])
        self.assertIsNone(d.profile_game(g,self.ref)[0])

    def test_wrong_device_rejected(self):
        self.assertIsNone(d.profile_game(dataclasses.replace(self.new, devices=('m68000',)),self.ref)[0])

    def test_bad_dump_rejected(self):
        g = dataclasses.replace(self.new,roms=(dataclasses.replace(self.new.roms[0],status='baddump'),)+self.new.roms[1:])
        self.assertIsNone(d.profile_game(g,self.ref)[0]); self.assertEqual(g.signatures(),(None,None))

    def test_duplicate_slot_rejected(self):
        g = dataclasses.replace(self.new,roms=self.new.roms+(self.new.roms[0],))
        self.assertIsNone(d.profile_game(g,self.ref)[0])

    def test_bios_extra_allowed_but_shared_change_rejected(self):
        extra = dataclasses.replace(self.new,roms=self.new.roms+(rom('other.bin','mainbios',0,131072,'d','other'),))
        self.assertIsNotNone(d.profile_game(extra,self.ref)[0])
        bad = dataclasses.replace(self.new,roms=self.new.roms[:3]+(rom('bios.bin','mainbios',0,131072,'d','euro'),))
        self.assertIsNone(d.profile_game(bad,self.ref)[0])

    def test_preliminary_and_disk_rejected(self):
        for g in (dataclasses.replace(self.new,driver='preliminary'),dataclasses.replace(self.new,disks=True)):
            self.assertIsNone(d.profile_game(g,self.ref)[0])

    def test_names_not_used_in_content_signature(self):
        g = dataclasses.replace(self.new,roms=(dataclasses.replace(self.new.roms[0],name='other.p1'),)+self.new.roms[1:])
        self.assertEqual(g.signatures(),self.new.signatures())
        g2 = dataclasses.replace(g,roms=(dataclasses.replace(g.roms[0],offset=1),)+g.roms[1:])
        self.assertEqual(g2.signatures()[0],g.signatures()[0]); self.assertNotEqual(g2.signatures()[1],g.signatures()[1])

    def test_logiqx_without_layout_report_only(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.xml'
            p.write_text('<datafile><game name="test"><description>Title</description><rom name="test.bin" size="12" crc="'+('a'*8)+'" sha1="'+('b'*40)+'"/></game></datafile>')
            games,meta=d.read_dat(p)
            self.assertIsNotNone(games['test'].signatures()[0]); self.assertIsNone(games['test'].signatures()[1]); self.assertEqual(meta['format'],'datafile')

    def test_duplicate_dat_entry(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.xml';p.write_text('<mame><machine name="same"/><machine name="same"/></mame>')
            with self.assertRaisesRegex(ValueError,'duplicate'):
                d.read_dat(p)

    def test_csv_formula_protection(self):
        self.assertEqual(d.csv_value('=1+2'),"'=1+2")
        self.assertEqual(d.csv_value('Normal'),'Normal')

    def test_stage_real_generator_and_no_source_edit(self):
        entry,_=d.profile_game(self.new,self.ref)
        before={p:(ROOT/p).read_bytes() for p in (ext.CPP,ext.LST)}
        with tempfile.TemporaryDirectory() as td:
            out=Path(td);d.stage(ROOT,out,'test_dat_importer_fixture',[entry])
            overlay=out/'repo-overlay'
            self.assertIn('ROM_START( mslugx_testdat )',(overlay/ext.CPP).read_text())
            self.assertIn('\nmslugx_testdat\n',(overlay/ext.LST).read_text())
            manifest=json.loads((overlay/'extensions/test_dat_importer_fixture/manifest.json').read_text())
            self.assertEqual(manifest['games'],[entry])
            with zipfile.ZipFile(out/'launchers/mslugx_testdat.zip') as z:
                self.assertEqual(z.namelist(),[])
        self.assertEqual(before,{p:(ROOT/p).read_bytes() for p in (ext.CPP,ext.LST)})

if __name__=='__main__': unittest.main()
