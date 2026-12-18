#!/usr/bin/env python3
"""Generate explicitly scoped HBMAME ROM-only extensions from JSON manifests."""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

CPP = Path("src/hbmame/drivers/mslugx.cpp")
LST = Path("src/hbmame/hbmame.lst")
PROFILE = "mslugx-v1"
TEMPLATE_HASH = "be5b71042a09dcb8143e4a94e93019e20dcc5bedc8051ca7797fccf3c04f8ba5"
SLOTS = {"250ce.p1": 0x100000, "250.p2": 0x400000}
ID = re.compile(r"[a-z0-9_]{1,16}\Z")
FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}\Z")
LOAD = re.compile(r'(ROM_LOAD16_WORD_SWAP\( )"([^"]+)"(, 0x[0-9a-f]+, (0x[0-9a-f]+), CRC\()([0-9a-f]{8})(\) SHA1\()([0-9a-f]{40})(\) \))')
MARK = "// HBMAME-ENHANCED "

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def fields(obj, required, where):
    require(isinstance(obj, dict) and set(obj) == set(required), "Unexpected/missing fields: " + where)

def safe_text(value, where):
    require(isinstance(value, str) and 0 < len(value) <= 250
            and all(32 <= ord(c) < 127 for c in value)
            and not any(c in value for c in ('"', '\\')), "Invalid printable ASCII text: " + where)
    return value

def manifest_games(root, modules):
    games = []
    seen = set()
    manifests = sorted((root / "extensions").glob("*/manifest.json"))
    require(bool(manifests), "No extension manifests found")
    available = {p.parent.name for p in manifests}
    if modules is not None:
        require(set(modules) <= available, "Unknown module(s): " + str(set(modules) - available))
    for p in manifests:
        m = json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=no_duplicate_keys)
        fields(m, ("schema_version", "module", "description", "games"), str(p))
        require(type(m["schema_version"]) is int and m["schema_version"] == 1 and m["module"] == p.parent.name, "Bad manifest version/module: " + str(p))
        safe_text(m["description"], "description")
        require(isinstance(m["games"], list), "games must be a list")
        for g in m["games"]:
            fields(g, ("id", "profile", "parent", "year", "author", "title", "status", "rom_overrides"), str(p))
            n = g["id"]
            require(isinstance(n, str) and ID.fullmatch(n), "Invalid shortname: " + str(n))
            require(n not in seen, "Duplicate extension shortname: " + n)
            seen.add(n)
            require(g["profile"] == PROFILE and g["parent"] == "mslugx", "Unsupported profile/parent: " + n)
            require(type(g["year"]) is int and 1970 <= g["year"] <= 2100, "Invalid year: " + n)
            safe_text(g["author"], n); safe_text(g["title"], n)
            require(g["status"] in ("untested", "user-tested"), "Invalid status: " + n)
            overrides = g["rom_overrides"]
            require(isinstance(overrides, list) and 1 <= len(overrides) <= len(SLOTS), "Need one or two overrides: " + n)
            used = set()
            for o in overrides:
                fields(o, ("replaces", "filename", "size", "crc32", "sha1"), n)
                slot = o["replaces"]
                require(isinstance(slot, str) and slot in SLOTS and slot not in used, "Invalid/duplicate slot: " + n)
                used.add(slot)
                require(type(o["size"]) is int and o["size"] == SLOTS[slot], "Incorrect ROM size: " + n)
                require(isinstance(o["filename"], str) and FILENAME.fullmatch(o["filename"]) and ".." not in o["filename"], "Invalid ROM filename: " + n)
                require(isinstance(o["crc32"], str) and re.fullmatch(r"[0-9a-f]{8}", o["crc32"]), "Invalid CRC32: " + n)
                require(isinstance(o["sha1"], str) and re.fullmatch(r"[0-9a-f]{40}", o["sha1"]), "Invalid SHA1: " + n)
            if modules is None or m["module"] in modules:
                games.append((m["module"], g))
    return sorted(games, key=lambda item: item[1]["id"])

def no_duplicate_keys(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, "Duplicate JSON key: " + k)
        obj[k] = v
    return obj

def remove_block(text, label):
    start = MARK + "BEGIN " + label
    end = MARK + "END " + label
    a, b = text.count(start), text.count(end)
    require(a == b and a <= 1, "Broken generated markers: " + label)
    if a:
        pat = re.compile(r"^" + re.escape(start) + r"\n.*?^" + re.escape(end) + r"\n", re.M | re.S)
        text, count = pat.subn("", text)
        require(count == 1, "Malformed generated section: " + label)
    return text

def block(label, content):
    return MARK + "BEGIN " + label + "\n" + content + MARK + "END " + label + "\n"

def render(root, modules=None):
    cp = root / CPP
    lp = root / LST
    orig_cpp = cp.read_text(encoding="utf-8")
    orig_lst = lp.read_text(encoding="utf-8")
    cpp = remove_block(remove_block(orig_cpp, "ROMS"), "GAMES")
    lst = remove_block(orig_lst, "LIST")
    require(MARK not in cpp and MARK not in lst, "Unexpected generated markers")
    tmpl = re.findall(r"^ROM_START\( mslugxz62 \).*?^ROM_END$", cpp, re.M | re.S)
    require(len(tmpl) == 1, "Expected one mslugxz62 ROM definition")
    tmpl = tmpl[0]
    require(hashlib.sha256(tmpl.encode()).hexdigest() == TEMPLATE_HASH, "Template changed: review the source and profile before regenerating")
    reg = r'^GAME\(\s*1999,\s*mslugxz62,\s*mslugx,\s*neogeo_noslot,\s*neogeo,\s*neogeo_state,\s*init_mslugx,\s*ROT0,\s*"hack",\s*"Metal Slug X \(Hybrid Bullets Version\)",\s*MACHINE_SUPPORTS_SAVE\s*\)'
    require(bool(re.search(reg, cpp, re.M)), "Template GAME registration changed")
    require("@source:mslugx.cpp\n" in lst and re.search(r"^mslugxz62\s*$", lst, re.M), "Missing driver-list anchor")
    section = lst.split("@source:mslugx.cpp\n", 1)[1].split("@source:", 1)[0]
    require(bool(re.search(r"^mslugxz62\s*$", section, re.M)), "Wrong driver-list source section")
    entries = manifest_games(root, modules)
    roms, registrations, ids, report = [], [], [], []
    for module, g in entries:
        n = g["id"]
        require(not re.search(r"(?m)^\s*" + re.escape(n) + r"(?:\s|$)", lst), "Shortname already registered upstream: " + n)
        require(not re.search(r"\bROM_START\s*\(\s*" + re.escape(n) + r"\s*\)", cpp) and not re.search(r"(?m)^\s*GAME\w*\(\s*[^,]+,\s*" + re.escape(n) + r"\s*,", cpp), "Shortname already defined: " + n)
        overrides = {o["replaces"]: o for o in g["rom_overrides"]}
        changed = set()
        def substitute(m):
            slot = m[2]
            if slot not in overrides:
                return m[0]
            o = overrides[slot]
            require(int(m[4], 16) == o["size"], "Template slot size changed")
            changed.add(slot)
            return m[1] + '"' + o["filename"] + '"' + m[3] + o["crc32"] + m[6] + o["sha1"] + m[8]
        body = LOAD.sub(substitute, tmpl.replace("ROM_START( mslugxz62 )", "ROM_START( " + n + " )"))
        require(changed == set(overrides), "Override didn't match exactly: " + n)
        roms.append(body)
        registrations.append(f'GAME( {g["year"]}, {n}, mslugx, neogeo_noslot, neogeo, neogeo_state, init_mslugx, ROT0, "{g["author"]}", "{g["title"]}", MACHINE_SUPPORTS_SAVE )')
        ids.append(n)
        report.append({"module": module, "shortname": n, "title": g["title"], "parent": "mslugx", "status": g["status"]})
    if ids:
        pos = re.search(r"^GAME\(", cpp, re.M).start()
        cpp = cpp[:pos] + block("ROMS", "\n\n".join(roms) + "\n") + cpp[pos:]
        require(cpp.endswith("\n"), "Source must end in newline")
        cpp += block("GAMES", "\n".join(registrations) + "\n")
        anchor = "\nmslugxz62\n"
        require(lst.count(anchor) == 1, "Driver-list anchor is ambiguous")
        lst = lst.replace(anchor, "\n" + block("LIST", "\n".join(ids) + "\n") + "mslugxz62\n", 1)
    return {cp: cpp, lp: lst}, report

def write_launchers(folder, records):
    folder.mkdir(parents=True, exist_ok=True)
    for g in records:
        dest = folder / (g["shortname"] + ".zip")
        if dest.exists():
            require(dest.is_file() and zipfile.is_zipfile(dest), "Refusing to overwrite: " + str(dest))
            with zipfile.ZipFile(dest) as z:
                require(not z.namelist(), "Refusing to overwrite non-empty ZIP: " + str(dest))
        else:
            with zipfile.ZipFile(dest, "x"):
                pass

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="Compare generated code with files; write nothing")
    group.add_argument("--apply", action="store_true", help="Regenerate marked sections")
    parser.add_argument("--modules", help="Comma-separated module names; default all")
    parser.add_argument("--launchers", type=Path, help="Create empty ZIPs in a separate directory (apply only)")
    a = parser.parse_args()
    try:
        require(not a.check or a.launchers is None, "--check cannot write launchers")
        modules = a.modules.split(",") if a.modules is not None and a.modules else ([] if a.modules == "" else None)
        files, records = render(a.root.resolve(), modules)
        stale = [p for p, value in files.items() if p.read_text(encoding="utf-8") != value]
        if a.check:
            require(not stale, "Generated files stale: " + ", ".join(map(str, stale)) + "; use --apply then review git diff")
        else:
            for p in stale:
                p.write_text(files[p], encoding="utf-8", newline="\n")
            if a.launchers:
                write_launchers(a.launchers, records)
        print(f"{len(records)} extension(s); {len(stale)} file(s) {'changed' if a.apply else 'stale'}")
        for item in records:
            print(f"{item['module']}: {item['shortname']} — {item['status']}")
    except (ValueError, OSError, AttributeError, TypeError, KeyError) as exc:
        print(f"Extension validation failed: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
