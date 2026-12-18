# HBMAME Enhanced — modular extensions v0.1

## What this release does

This is an overlay for JazzB1322/hbmame-libretro's **psarcade-enhanced**
branch, based on the exact five-clone patch tested on the AYN Thor. It makes
the manifests the source of truth and leaves the upstream emulator engine
alone. The generated portions of mslugx.cpp and hbmame.lst are marked
so future generation replaces only those sections. Existing HBMAME games
remain in the source. No ROMs, BIOS binaries, patches to commercial game
data, executable core or DAT files are included.

The only supported profile is **mslugx-v1**: two 68000 program ROM slots,
using the verified mslugxz62 layout, neogeo_noslot / init_mslugx.
Other hardware, changed graphics/audio, ROM_CONTINUE, alternate EEPROM,
protection changes and entirely new drivers need reviewed profiles.
The generator refuses them rather than guessing.

## Install on the experimental branch

Back up your working core and use the psarcade-enhanced branch, not master.
The pre-generated replacements are derived from the previous tested patch.
The exact migration patch (docs/migrate-pilot.patch) changes only comments
and blank lines around the five known definitions. For a repo that has
changed since the pilot, do not overwrite the entire source files.
Use Git's patch check instead:

```powershell
git switch psarcade-enhanced
git status --short
git apply --check C:/path/to/extracted/docs/migrate-pilot.patch
git apply C:/path/to/extracted/docs/migrate-pilot.patch
```

Only proceed with apply if check passed and the working tree is clean.
Copy the new tools, extensions, docs, schemas and tests into the corresponding
repository directories, adding files rather than replacing whole folders.
If using GitHub's web uploader and the branch still has exactly the two
files from the original experimental ZIP, you can upload the supplied
src/hbmame/drivers/mslugx.cpp and src/hbmame/hbmame.lst to their corresponding
paths, alongside the added files under their paths. Review the GitHub diff:
the two existing files should only have the marker changes described above.
Do not upload the outer ZIP. You do not have to modify the original README.

## Local commands (Python 3.10+; no pip packages)

Run from the repository root. Use python3 on Linux/macOS or py -3 on Windows.

```powershell
py -3 tools/enhanced_extensions.py --check
py -3 -m unittest discover -s tests -p test_extensions.py -v
```

After editing a manifest:

```powershell
py -3 tools/enhanced_extensions.py --apply
py -3 tools/enhanced_extensions.py --check
git diff
```

For experimental module selection, add --modules psarcade or
--modules community to both apply and check. The default uses all modules.
This selects extra clone definitions only, not hardware families or a smaller
core. If building a subset, restore the all-module generated files before
committing to keep the checked-in default reproducible.

For empty ZIP launchers in a separate staging directory (never point at ROMs):

```powershell
py -3 tools/enhanced_extensions.py --apply --launchers ../enhanced-launchers
```

The tool refuses to overwrite a non-empty ZIP. Merge launchers into the
appropriate parent archive directory without overwriting original ROMs.
A given clone still requires the right ROM data and BIOS.

## Add validation to the Android workflow

Keep the current successful optimised YAML (NDK r29, ccache, manual trigger).
Immediately after Checkout source and before installing dependencies, add:

```yaml
      - name: Validate extension manifests
        run: |
          python3 tools/enhanced_extensions.py --check
          python3 -m unittest discover -s tests -p test_extensions.py -v
```

The default workflow validates the checked-in all-module generated source.
If validation fails because of stale generated sections, regenerate locally
and commit the JSON and both updated generated files together. Full core
compilation remains manual. Existing other workflows still keep their own
triggers; changing this workflow does not disable them.

## Contributing a ROM-only hack

1. Use extensions/community/manifest.json, or create a new folder with its
   own manifest.json (module field must match the folder name).
2. Create a game entry following schemas/manifest-v1.schema.json. Set
   status to untested until someone actually plays it.
3. Use a unique lowercase shortname (1–16 letters, digits or underscores).
   Provide the actual ROM filename, byte length, CRC32 and SHA-1 for every
   changed slot. Obtain these from files you're entitled to use.
4. For mslugx-v1, the valid replacements are 250ce.p1 (1048576 bytes)
   and 250.p2 (4194304 bytes). The profile inherits all other ROMs.
5. Regenerate, review diff, run tests and submit a pull request. Include
   authorship, permission/license information and a test report; submit only
   source metadata, not copyrighted ROMs or BIOS. Preserve upstream notices.
6. An upstream equivalent may already exist; discuss deliberate aliases
   rather than assuming a different shortname means a different hack.

Never hand-edit generated marker sections; use JSON. The pilot preserves original
shortnames, author fields and dates; Hybrid Bullets is an intentional alias
for an existing HBMAME game. The existing source license headers are retained.
Review all project/upstream licensing before distributing modified binaries.

## Limits and next steps

The validator checks allowed layouts, shortname conflicts in the driver list,
duplicate JSON keys, slot sizes, hash formatting, template fingerprint and
generated-file consistency. It does not check actual ROM bytes, identify every
existing equivalent variant, verify authorship/licenses, or guarantee gameplay.
A successful Python test does not replace compilation and on-device tests.
User-tested describes the original five-entry core, not a fresh modular build.

Next: add a separate DAT importer that compares complete ROM region/offset/size
layouts, queues safe Metal Slug X candidates and reports rejected layouts;
extend approved template profiles one family at a time. Runtime plug-ins,
arbitrary custom drivers and multi-platform edition builds are future work.
