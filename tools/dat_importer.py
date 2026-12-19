#!/usr/bin/env python3
"""Conservative arcade DAT catalogue comparison and mslugx-v1 manifest staging.
Python 3.10+, standard library only. No ROM binaries are read or distributed.
"""
import argparse
import collections
import csv
import hashlib
import json
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import enhanced_extensions as ext

HEX8 = re.compile(r'[0-9a-f]{8}\Z')
HEX40 = re.compile(r'[0-9a-f]{40}\Z')
MODULE = re.compile(r'[a-z0-9_]{1,40}\Z')
SLOT_KEYS = {('maincpu', 0, 1048576): '250ce.p1',
             ('maincpu', 0x100000, 4194304): '250.p2'}
# Fingerprint of the reference's non-selectable ROM tuples, checked against
# the supplied HBMAME 0.289.6 XML and the tested generator template.
REFERENCE_LAYOUT = 'f97c8a11a1960eb3d9ef902b33ea0bdf968ec5d6eeb6f4797cfdfe707c8c1637'

@dataclass(frozen=True, slots=True)
class Rom:
    name: str
    region: str
    offset: int
    size: int
    crc: str
    sha1: str
    bios: str
    status: str
    optional: bool

    def valid(self):
        return self.size > 0 and bool(HEX8.fullmatch(self.crc) and HEX40.fullmatch(self.sha1)) and self.status == 'good' and not self.optional

    def key(self):
        return self.region, self.offset, self.size

    def content(self):
        return self.size, self.crc, self.sha1

    def layout(self):
        return self.key() + (self.crc, self.sha1)

@dataclass(slots=True)
class Game:
    name: str
    title: str
    year: str
    author: str
    source: str
    parent: str
    romof: str
    driver: str
    emulation: str
    incomplete: bool
    artwork: bool
    devices: tuple
    rotate: tuple
    runnable: bool
    roms: tuple
    disks: bool
    samples: bool

    def active(self):
        return tuple(r for r in self.roms if not r.bios)

    def signatures(self):
        # No false "exact" for disk/sample/optional/undumped sets, or ROMless entries.
        rs = self.active()
        if not rs or self.disks or self.samples or not all(r.valid() for r in rs):
            return None, None
        content = tuple(sorted(r.content() for r in rs))
        layout = tuple(sorted(r.layout() for r in rs)) if all(r.region and r.offset >= 0 for r in rs) else None
        return content, layout


def number(s, base):
    try:
        return int(s, base)
    except (ValueError, TypeError):
        return -1


def read_dat(path):
    games = {}
    iterator = ET.iterparse(path, events=('start', 'end'))
    _, root = next(iterator)
    if root.tag not in ('mame', 'datafile'):
        raise ValueError(f'Unsupported XML root {root.tag!r}: expected MAME listxml or Logiqx datafile')
    version = root.get('build', '')
    for event, el in iterator:
        if event != 'end' or el.tag not in ('machine', 'game'):
            continue
        name = el.get('name', '')
        if not name or name in games:
            raise ValueError(f'Missing or duplicate DAT shortname: {name!r}')
        driver = el.find('driver')
        d = driver.attrib if driver is not None else {}
        rs = tuple(Rom(r.get('name', ''), r.get('region', ''), number(r.get('offset'), 16),
                       number(r.get('size'), 10), r.get('crc', '').lower(), r.get('sha1', '').lower(),
                       r.get('bios', ''), r.get('status', 'good'), r.get('optional') == 'yes')
                   for r in el.findall('rom'))
        devices = tuple(sorted('ng_memcard' if x.get('name') == 'hbng_memcard' else x.get('name', '') for x in el.findall('device_ref')))
        games[name] = Game(name, el.findtext('description', name), el.findtext('year', ''), el.findtext('manufacturer', ''),
                           el.get('sourcefile', ''), el.get('cloneof', ''), el.get('romof', ''),
                           d.get('status', 'unknown'), d.get('emulation', 'unknown'), d.get('incomplete') == 'yes',
                           d.get('requiresartwork') == 'yes', devices, tuple(x.get('rotate', '') for x in el.findall('display')),
                           el.get('runnable', 'yes') != 'no' and not any(el.get(k) == 'yes' for k in ('isbios','isdevice','ismechanical')),
                           rs, el.find('disk') is not None, bool(el.get('sampleof') or el.find('sample') is not None))
        root.remove(el)
    return games, {'format': root.tag, 'build': version, 'entries': len(games)}


def fingerprint(layout):
    return hashlib.sha256(json.dumps(layout, separators=(',', ':')).encode()).hexdigest()


def check_reference(reference):
    _, layout = reference.signatures()
    ext.require(layout is not None and fingerprint(layout) == REFERENCE_LAYOUT,
                'HBMAME reference ROM layout differs from the approved profile; review before importing')
    ext.require(reference.name == 'mslugxz62' and reference.parent == 'mslugx' and reference.romof == 'mslugx', 'Wrong profile reference')
    ext.require(reference.devices and 'mslugx_prot' in reference.devices and reference.rotate == ('0',), 'Reference hardware not approved')
    ext.require(reference.driver == reference.emulation == 'good' and not reference.incomplete and not reference.artwork, 'Reference driver status not approved')
    return reference


def profile_game(g, reference):
    """Return a manifest entry or a concrete reason for manual review."""
    if g.parent != 'mslugx' or g.romof != 'mslugx':
        return None, 'no approved parent/ROM dependency profile'
    if g.driver != 'good' or g.emulation != 'good' or g.incomplete or g.artwork:
        return None, 'source driver not marked fully working or requires artwork'
    if g.disks or g.samples:
        return None, 'disk or sample dependency'
    if not g.devices or g.devices != reference.devices or g.rotate != reference.rotate:
        return None, 'device/display configuration differs or unavailable'
    rs, ts = g.active(), reference.active()
    if not all(r.valid() and r.region and r.offset >= 0 for r in rs):
        return None, 'missing/invalid ROM hashes, layout, optional or bad dump'
    a, b = {r.key(): r for r in rs}, {r.key(): r for r in ts}
    if len(a) != len(rs) or len(b) != len(ts) or a.keys() != b.keys():
        return None, 'ROM region/offset/size layout differs or overlaps'
    # The upstream template inherits all its BIOS choices. Source-only BIOS
    # alternatives are NOT ported; reject a shared BIOS ID with changed bytes.
    bios = {(r.bios, r.region, r.offset): r for r in reference.roms if r.bios}
    source_bios = {(r.bios, r.region, r.offset): r for r in g.roms if r.bios}
    if len(source_bios) != sum(bool(r.bios) for r in g.roms):
        return None, 'duplicate selectable BIOS slot'
    if any(k in bios and (not r.valid() or r.content() != bios[k].content()) for k, r in source_bios.items()):
        return None, 'shared BIOS option differs'
    if not source_bios or not source_bios.keys() & bios.keys():
        return None, 'no common selectable BIOS evidence'
    overrides = []
    for key, r in sorted(a.items()):
        t = b[key]
        if key not in SLOT_KEYS:
            if r.content() != t.content():
                return None, f'changed non-program ROM: {r.region}@{r.offset:x}'
            continue
        if r.content() != t.content() or r.name != t.name:
            if not ext.FILENAME.fullmatch(r.name) or '..' in r.name:
                return None, 'ROM filename not accepted by generator'
            overrides.append(dict(replaces=SLOT_KEYS[key], filename=r.name, size=r.size, crc32=r.crc, sha1=r.sha1))
    if not overrides:
        return None, 'no program override; existing template may be used'
    if not ext.ID.fullmatch(g.name) or not re.fullmatch(r'\d{4}', g.year) or not 1970 <= int(g.year) <= 2100:
        return None, 'shortname or year unsupported by manifest'
    try:
        ext.safe_text(g.author, 'author'); ext.safe_text(g.title, 'title')
    except ValueError:
        return None, 'title or author cannot be represented verbatim in current schema'
    entry = dict(id=g.name, profile=ext.PROFILE, parent=g.parent, year=int(g.year), author=g.author,
                 title=g.title, status='untested', rom_overrides=overrides)
    return entry, 'approved program-only layout; HBMAME BIOS retained; runtime untested'


def repo_ids(root):
    entries = ext.manifest_games(root, None)
    registered = ext.remove_block((root / ext.LST).read_text(encoding='utf-8'), 'LIST')
    ids = set(re.findall(r'(?m)^\s*([a-z0-9_]+)\s*(?://[^\n]*)?$', registered))
    return ids, {g['id']: g for _, g in entries}


def analyse(source, target, root, parent_filter=None, allow_aliases=False):
    registered, installed = repo_ids(root)
    ext.require('mslugxz62' in target, 'Target DAT lacks approved mslugxz62 template')
    ref = check_reference(target['mslugxz62'])
    content_index, layout_index = collections.defaultdict(list), collections.defaultdict(list)
    target_sig = {}
    for n, g in target.items():
        if g.runnable:
            c, l = g.signatures(); target_sig[n] = (c, l)
            if c is not None: content_index[c].append(n)
            if l is not None: layout_index[l].append(n)
    rows, candidates = [], []
    for n, g in sorted(source.items()):
        if parent_filter and n != parent_filter and g.parent != parent_filter:
            continue
        c, l = g.signatures()
        exact = sorted(layout_index.get(l, [])) if l is not None else []
        same_content = sorted(content_index.get(c, [])) if c is not None else []
        reason = ''
        if not g.runnable:
            state = 'excluded_non_game'; reason = 'BIOS, device, mechanical or non-runnable entry'
        elif n in installed:
            state = 'existing_extension'; reason = 'already in local manifest; not replaced'
        elif n in target or n in registered:
            if n in exact:
                state = 'same_name_layout_match'; reason = 'same shortname and non-selectable ROM layout; runtime not verified'
            else:
                state = 'same_name_review'; reason = 'registered shortname; differing/unverifiable layout or target DAT absent; no overwrite'
        elif g.driver == 'preliminary' or g.emulation == 'preliminary' or g.incomplete:
            state = 'source_flagged_review'; reason = 'source DAT preliminary or incomplete; not proof of gameplay failure'
        else:
            entry, reason = profile_game(g, ref)
            if exact and not allow_aliases:
                state = 'renamed_layout_match'; reason = 'existing layout match; use existing ID or explicitly enable aliases'
            elif entry is not None:
                state = 'import_candidate_alias' if exact else 'import_candidate'
                candidates.append(entry)
            elif exact:
                state = 'renamed_layout_match'; reason = 'existing layout match; alias not supported by profile'
            elif same_content:
                state = 'content_match_review'; reason = 'matching ROM hash multiset but layout differs/unavailable; ' + reason
            else:
                state = 'manual_review'
        rows.append(dict(shortname=n,title=g.title,year=g.year,author=g.author,parent=g.parent,romof=g.romof,
                         sourcefile=g.source,source_driver=g.driver,source_emulation=g.emulation,
                         status=state,reason=reason,layout_matches='; '.join(exact),content_matches='; '.join(same_content),
                         selectable_bios_count=sum(bool(r.bios) for r in g.roms)))
    return rows, candidates


def csv_value(v):
    # Prevent formula interpretation when reports are opened in Excel.
    return "'" + v if isinstance(v, str) and v.lstrip().startswith(('=', '+', '-', '@', '\t', '\r', '\n')) else v


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: csv_value(v) for k, v in row.items()})


def stage(root, output, module, candidates):
    ext.require(MODULE.fullmatch(module), 'Invalid module name')
    ext.require(not (root / 'extensions' / module).exists(), 'Module already exists; use a new module name')
    if not candidates:
        return
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        shutil.copytree(root / 'extensions', temp / 'extensions')
        for p in (ext.CPP, ext.LST):
            (temp / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / p, temp / p)
        path = Path('extensions') / module / 'manifest.json'
        (temp / path).parent.mkdir(parents=True)
        manifest = dict(schema_version=1, module=module, description='DAT-imported program-only candidates; gameplay untested', games=candidates)
        (temp / path).write_text(json.dumps(manifest, indent=2, ensure_ascii=True)+'\n', encoding='utf-8')
        files, records = ext.render(temp)
        for p, text in files.items():
            p.write_text(text, encoding='utf-8', newline='\n')
        checked, _ = ext.render(temp)
        ext.require(all(p.read_text(encoding='utf-8') == t for p,t in checked.items()), 'Staged output is not reproducible')
        overlay = output / 'repo-overlay'
        for p in (path, ext.CPP, ext.LST):
            (overlay / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(temp / p, overlay / p)
        ext.write_launchers(output / 'launchers', [r for r in records if r['module'] == module])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--target', type=Path, required=True)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True, help='New or empty directory, separate from repository and ROMs')
    p.add_argument('--parent', help='Only report this parent and its direct clones (default: whole catalogue)')
    p.add_argument('--module', default='psarcade_bulk')
    p.add_argument('--allow-aliases', action='store_true', help='Also propose approved profile clones with existing layout matches')
    p.add_argument('--stage', action='store_true', help='Create reviewable overlay and empty launchers; never edits repository')
    p.add_argument('--only', help='Comma-separated candidate shortnames to stage; report still covers selected catalogue')
    a = p.parse_args()
    try:
        root, out = a.root.resolve(), a.out.resolve()
        ext.require(not out.is_relative_to(root), 'Output must be outside repository')
        ext.require(not out.exists() or (out.is_dir() and not any(out.iterdir())), 'Output must be new or empty')
        ext.require(MODULE.fullmatch(a.module), 'Invalid module name')
        ext.require(not a.only or a.stage, '--only requires --stage')
        files, _ = ext.render(root)
        ext.require(all(p.read_text(encoding='utf-8') == t for p,t in files.items()), 'Repository generated files stale; run generator check first')
        source, sm = read_dat(a.source); target, tm = read_dat(a.target)
        rows, candidates = analyse(source, target, root, a.parent, a.allow_aliases)
        selected = candidates
        if a.only:
            wanted = set(a.only.split(','))
            ext.require(wanted <= {g['id'] for g in candidates}, 'Some selected IDs are not approved candidates')
            selected = [g for g in candidates if g['id'] in wanted]
        out.mkdir(parents=True, exist_ok=True)
        fields = ['shortname','title','year','author','parent','romof','sourcefile','source_driver','source_emulation','status','reason','layout_matches','content_matches','selectable_bios_count']
        write_csv(out / 'catalogue.csv', rows, fields)
        write_csv(out / 'manual-review.csv', [r for r in rows if r['status'].endswith('review')], fields)
        write_csv(out / 'candidates.csv', [r for r in rows if r['status'].startswith('import_candidate')], fields)
        (out / 'candidate-manifest.json').write_text(json.dumps(dict(schema_version=1,module=a.module,description='DAT-imported program-only candidates; gameplay untested',games=candidates),indent=2)+'\n',encoding='utf-8')
        summary = dict(source=sm,target=tm,parent_filter=a.parent,allow_aliases=a.allow_aliases,rows=len(rows),counts=dict(collections.Counter(r['status'] for r in rows)),candidates=len(candidates),staged=len(selected) if a.stage else 0,
                       caveats=['XML metadata only, not actual ROM availability or gameplay','Selectable BIOS alternatives excluded from catalogue hashes; target BIOS inherited by profile','ROM macros, load transforms and init code cannot be reconstructed reliably from DAT alone','Standalone target DAT may differ from compiled libretro revision'])
        if a.stage: stage(root,out,a.module,selected)
        (out / 'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(summary,indent=2))
    except (ValueError, OSError, ET.ParseError, KeyError, TypeError) as e:
        print(f'Import failed: {e}',file=sys.stderr); return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
