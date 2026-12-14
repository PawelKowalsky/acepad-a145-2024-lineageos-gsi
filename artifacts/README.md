# artifacts/

Data measured on the tested Acepad A145-2024 (2026-12-14). No user data, no serial
numbers.

| File | What |
|---|---|
| `parts.xml` | physical partition table as printed by `spd_dump partition_list` (73 entries, sizes in MB) |
| `super_meta_new.bin` | the validated extended liblp metadata (1,128 bytes, header 256 + tables 872): `system_a` = 2 extents, 2,431.3 MB. Shipped as a reference; `scripts/build_super_meta.py` regenerates it byte-identically from `super_head.bin`. |
| `fstab.m107_9863a_64_s.txt` | first-stage fstab extracted from the `vendor_boot_a` ramdisk (note the two `/system` lines: `erofs` and `ext4`) |
| `avb-info.txt` | `avbtool info_image` output for `vbmeta_a` (chain descriptors, OEM key) and `vbmeta_system_a` (hashtree over `system`) |

Not included (too large / device specific): `super_head.bin` (4 MB dump of your own
device's `super` head), `super_new.img` (5.6 GB), the GSI image, the stock partitions.
Dump them from your own device as described in `docs/07-restore-stock.md` — the metadata
of a different unit of the same model may differ slightly, always regenerate from
your own `super_head.bin`.
