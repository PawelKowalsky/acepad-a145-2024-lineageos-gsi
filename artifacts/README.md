# artifacts/

Data measured on the tested Acepad A145-2024 (2026-12-14). No user data, no serial
numbers.

| File | What |
|---|---|
| `parts.xml` | physical partition table as printed by `spd_dump partition_list` (73 entries, sizes in MB) |
| `super_meta_new.bin` | the validated extended liblp metadata (1,128 bytes, header 256 + tables 872): `system_a` = 2 extents, 2,431.3 MB. Shipped as a reference; `scripts/build_super_meta.py` regenerates it byte-identically from `super_head.bin`. |
| `super_meta_new23_pad.bin` | slot 0 of the **three-extent** metadata used for LineageOS 23.2 (65,536 bytes, md5 `2b0d1e7fd438a388f40afdd69e6a1175`): `system_a` = 3 extents, 2,733,260,800 bytes. Regenerate with `scripts/lp_extents.py super_head_new.bin --extend-to 2733260800 --out super_head_new23.bin` (head md5 `ba4729a2b208f93d0b5820b7560418f4`). |
| `fstab.m107_9863a_64_s.txt` | first-stage fstab extracted from the `vendor_boot_a` ramdisk (note the two `/system` lines: `erofs` and `ext4`) |
| `avb-info.txt` | `avbtool info_image` output for `vbmeta_a` (chain descriptors, OEM key) and `vbmeta_system_a` (hashtree over `system`) |

Not included (too large / device specific): `super_head.bin` (4 MB dump of your own
device's `super` head), `super_new.img` (5.6 GB), the GSI image, the stock partitions.
Dump them from your own device as described in `docs/07-restore-stock.md` — the metadata
of a different unit of the same model may differ slightly, always regenerate from
your own `super_head.bin`.
