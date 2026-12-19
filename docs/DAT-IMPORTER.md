# Universal DAT importer v0.1 — HBMAME Enhanced

## Scope and installation

This release is an additive importer for the existing modular v0.1 system (Build #7). It can compare a complete MAME listxml catalogue or Logiqx XML datafile against the HBMAME reference catalogue. Only the tested `mslugx-v1` program-ROM template is approved for automatic generation; all other hardware families are report-only. Text-format DATs, software-list XML, CHD imports, arbitrary C++ and runtime plugins are not supported. Requires Python 3.10+ and the existing `tools/enhanced_extensions.py`; no pip packages.

Add `tools/dat_importer.py`, `tests/test_dat_importer.py`, and this documentation to the corresponding paths. Keep the existing generator, schema, tests, and five pilot games. No change to the Android workflow is required for the pre-generated batch; optionally change the unittest pattern from `test_extensions.py` to `test_*.py` to include the 14 importer tests.

## Compare and stage

Run from the repository root. On Windows use `py -3`, on Linux/macOS use `python3`.

```powershell
py -3 tools/dat_importer.py --source C:/DAT/psarcade.xml --target C:/DAT/hbmame.xml --out C:/DAT/report
```

This scans the whole catalogue without writing repository files. Outputs include summary, full catalogue, manual review, candidates and a candidate manifest. A target DAT with the approved mslugxz62 reference is required; the bundled scan used HBMAME 0.289.6.

To stage only Metal Slug X, preserving original shortnames even for approved aliases:

```powershell
py -3 tools/dat_importer.py --source C:/DAT/psarcade.xml --target C:/DAT/hbmame.xml --parent mslugx --allow-aliases --stage --out C:/DAT/staged
```

Use `--only mslugxhc01,mslugxhc02` (example syntax; IDs must be actual approved candidates) to stage a subset, and `--module new_module_name` to choose a new module. Output must be empty and outside the repository and must not be your ROM directory. The importer never modifies the repository. A separate temporary copy of the existing manifests and source is passed to the original generator; regenerated files are validated for reproducibility. Existing modules are never overwritten. Review the three staged files in `repo-overlay/` before copying them into the repository. Commit the manifest and both generated source files together where possible. If your branch has changed since staging, rerun against the new branch locally rather than overwriting changes.

```powershell
py -3 tools/enhanced_extensions.py --check
py -3 -m unittest discover -s tests -p "test_*.py" -v
```

## Interpretation

- `same_name_layout_match` and `renamed_layout_match` mean matching non-selectable ROM region/offset/size/CRC/SHA1 multiset, not proof of gameplay or identical init code. `content_match_review` means identical hash/size multiset without matching layout. Repeated files are counted. Selectable BIOS alternatives are excluded from these signatures; non-selectable BIOS ROMs remain included. No matching is asserted for disk/sample dependent, optional, bad/undumped, or hash-incomplete sets.
- `same_name_review` is a collision or unverifiable existing name: never overwrite it. `existing_extension` is already in the local manifests; source status does not override the user-tested baseline.
- `source_flagged_review` reflects preliminary/incomplete source driver metadata for unregistered entries, not a confirmed failure on this emulator. `manual_review` includes unsupported profiles, changed graphics/audio, layout differences and metadata restrictions. Device/BIOS/ROM differences are not reconstructed blindly.
- `import_candidate` or `import_candidate_alias` is a metadata-qualified program-ROM change, not a tested game. Aliases are opt-in; the supplied batch enables aliases to retain original PSArcade shortnames and artwork IDs. All entries are marked untested. No ROM binary or BIOS is included.
- The profile checks non-selectable ROM layout against the pinned template reference, exact sizes, offsets, hashes of inherited non-program ROMs, device names and orientation, source driver flags and shared BIOS options. The HBMAME template's load transforms, driver init and BIOS choices are retained. The PSArcade DAT exposes additional BIOS options and a different advertised input player count; those are not ported. XML cannot encode all loading macros, memory mapping or protection code. Matching metadata is necessary but not sufficient.
- The scan uses a standalone HBMAME DAT, not a list extracted from the exact libretro core. Existing identifiers in the actual local driver list are also checked to avoid collisions. A compiled core and tests on your device remain necessary.

## Supplied batch

Full scan: PSArcade 0.245 (18,322 machine records), HBMAME 0.289.6 (9,854). 131 new Metal Slug X definitions (120 candidates and 11 aliases), 5 existing pilot definitions retained. `reports/archive-filename-check.csv` checks expected game ROM filenames against the user's earlier merged mslugx archive listing only. It cannot verify the data, actual installed archive, BIOS, or checksums; obtain ROMs legally. Empty ZIP launchers are intended for the merged archive directory beside mslugx.7z and the applicable Neo Geo BIOS. Never overwrite actual ROM archives. Keep Build #7 backed up.

When preparing future profiles, preserve upstream licensing and contributor credit; only distribute source and metadata you have permission to share. Treat external DAT metadata as untrusted input. Future stages need approved source-backed profiles for Metal Slug 1–5, other Neo Geo titles and additional systems.
