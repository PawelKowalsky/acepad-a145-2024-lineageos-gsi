# scripts/

Python 3 helpers used by the guides in `docs/`. Standard library only (no pip installs).

| Script | Purpose | Used in |
|---|---|---|
| `parse_super_meta.py` | parse the liblp metadata of a 4 MB `super` head dump: geometry, partitions, extents, free space | docs/05 |
| `build_super_meta.py` | build an extended metadata blob (adds a 2nd extent to `system_a`), validates the serializer byte-for-byte and checks the result with `lpdump` if installed | docs/05 |
| `make_head.py` | write the new metadata into all 3 slots of a 4 MB head file (for `spd_dump w super`) | docs/05 |
| `split_gsi.py` | split a GSI image at the 669,351,936-byte boundary into `gsi_part0` + `gsi_rest` | docs/06 |
| `dump_super.py` | read the used 2,869 MB of `super` in resumable 256 MB chunks via `spd_dump` | docs/06 |
| `build_super.py` | assemble `super_new.img` (5,872,025,600 B) from the dumped chunks + GSI | docs/06 |
| `verify_super.py` | sanity checks of `super_new.img` before flashing | docs/06 |
| `lp_extents.py` | print all partitions/extents of a head dump; `--extend-to BYTES` adds another extent to `system_a` (any number of extents) and rewrites all slots | docs/09 |
| `compose_super_update.py` | compose a new full `super` image for a GSI update: new head at 0, slices of the new GSI into the `system_a` extents, rest taken from the previous working image | docs/09 |
| `verify_gsi_in_super.py` | check composed image: metadata zone vs head, ext4 magic, and md5 of the concatenated extents vs the GSI image | docs/09 |
| `write_super_watcher.py` | wait for a fresh BootROM (0202), run `spd_dump w super <image>`, read back a metadata slot and compare its md5 | docs/09 |
| `reassemble_release.py` | join the three release parts (`super_new23g.img.part0..2`) into `super_new23g.img` and verify size + sha256 | docs/13 |

These scripts drive external tools that are **not** included here (download them from
their authors, see README "Credits"):

* `spd_dump` — TomKing062/spreadtrum_flash (CVE-capable fork)
* `gen_spl-unlock`, `chsize`, `fdl1-dl.bin`, `fdl2-dl.bin`, `fdl2-cboot.bin`,
  `misc-wipe.bin`, `custom_exec_no_verify_4ee8.bin` — release 1.72 of
  TomKing062/CVE-2022-38694_unlock_bootloader (asset `sc9863a_Itel_Vision_3.zip`)
* `lpdump` / `lpunpack` — ravindu644/android-lptools-static-x86_64 (optional, for
  validating the metadata)

The unlock sequence itself is a handful of `spd_dump` invocations and is written out
line by line in `docs/04-bootloader-unlock.md`.
