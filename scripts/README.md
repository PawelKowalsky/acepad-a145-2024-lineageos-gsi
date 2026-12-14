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
