# Per-game 68000 compatibility profiles

The default is the upstream strict 68000 address-error behavior. A profile
may be selected only for a registered extension game; the stock parent and
unrelated drivers do not inherit it.

The initial profile, `relaxed_noncritical_data_alignment_v1`, preserves the
Build #11 experimental behavior for the eleven Metal Slug X Multi Vehicle
variants sharing the verified 250_cme01.p2 ROM. The runtime gate requires the
plain M68000 device and the root :maincpu tag. Only the selected ordinary
data cycles omit the odd-address exception; instruction fetches, CPU-space
cycles, critical exception frames, and pre-instruction states retain their
checks. This is a title-specific emulation workaround, not general 68000
hardware accuracy. Sharing a ROM fingerprint is evidence for the initial
scope, not proof of gameplay correctness on every platform.

## Add or remove a game

1. Register the extension through its normal JSON module and generate its
   driver and list entries. Do not put ROM binaries in this repository.
2. Reproduce the alignment problem under strict emulation and document the
   exact title, affected gameplay, ROM checksums, and test result.
3. Add the exact extension ID to the games array in
   `compatibility/m68000.json`. The validator currently accepts only the
   existing mslugx-v1 / mslugx extension family. Additional hardware families
   require a separately reviewed profile/validator change.
4. Run from the repository root:
   ```sh
   python3 tools/enhanced_extensions.py --check
   python3 tools/m68000_compatibility.py --write
   python3 tools/m68000_compatibility.py --check
   python3 -m unittest discover -s tests -p "test_*.py" -v
   ```
5. Commit the JSON and generated header together. Test on target platforms,
   including an unaffected stock game. Removing an ID restores strict behavior
   for that game after regeneration and rebuilding.

The JSON is a **build-time** manifest, not a runtime plugin or external ROM
loader. The checked-in C++ header and generator/handler changes are shared
across supported build targets, so no platform-specific source patch is
needed. Platform builds and actual gameplay still require independent tests.

If merging future upstream CPU changes, review the generator and all of its
checked-in generated handlers together; do not blindly copy the old generated
files or relax every odd-address check.
