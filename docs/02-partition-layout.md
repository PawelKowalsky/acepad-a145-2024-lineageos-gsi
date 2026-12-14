# 02 — Partition layout

Measured with `spd_dump` on the tested device (2026-12-14). Sizes come from the
partition table (`artifacts/parts.xml`), 73 entries; A/B with active slot `_a`.

## Physical partitions (selected)

| Partition | Size | Notes |
|---|---|---|
| `splloader` | 4 MB (image 56,852 B) | first stage loader |
| `sml_a` | 1 MB (image 72,356 B) | secure monitor |
| `trustos_a` | 6 MB (image 2,578,596 B) | TrustOS (runs AVB verification) |
| `uboot_a` | 6 MB (image 889,636 B) | U-Boot + fastboot gadget |
| `boot_a` | 64 MB | kernel + ramdisk (header v4) |
| `vendor_boot_a` | 100 MB (image 104,818,688 B) | vendor ramdisk with fstab |
| `init_boot_a` | 8 MB | |
| `dtb_a` / `dtbo_a` | 8 MB each | |
| `super` | **5,600 MB** | dynamic partitions (below) |
| `metadata` | 16 MB | Virtual A/B metadata |
| `userdata` | 112,839 MB | |
| `vbmeta_a`, `vbmeta_system_a`, `vbmeta_system_ext_a`, `vbmeta_product_a`, `vbmeta_vendor_a`, `vbmeta_odm_a` | 1 MB each | AVB chain |
| `prodnv` | 10 MB | IMEI / MAC / calibration — never overwrite |
| `misc`, `miscdata` | 1 MB each | bootloader state (unlock flag lives in `miscdata` @ 8192) |
| `uboot_log` | 4 MB | U-Boot log ring buffer — the main diagnostic source |

## `super` as shipped

liblp metadata: version 10.2, `metadata_max_size` 65,536, 3 slots, logical block
size 4096, header flags `virtual_ab_device`. Geometry lives at offset 4096, a copy at
8192, the three metadata slots start at **12288**, 77824 and 143360.

| Logical partition | Sectors | Size | Physical start | Physical end |
|---|---:|---:|---:|---:|
| `system_a` | 1,307,328 | 638.34 MB | 1.0 MB (sector 2048) | 639.3 MB |
| `system_ext_a` | 600,888 | 293.40 MB | 640.0 MB | 933.4 MB |
| `vendor_a` | 1,253,088 | 611.86 MB | 934.0 MB | 1545.9 MB |
| `product_a` | 2,660,080 | 1299.34 MB | 1546.0 MB | 2845.3 MB |
| `vendor_dlkm_a` | 46,976 | 22.94 MB | 2846.0 MB | 2868.9 MB |
| `*_b` (all) | 0 | 0 | — | — |

**Free space inside `super`: 2,731 MB starting at 2,868.94 MB.**

Everything beyond 2,868.9 MB in the shipped `super` is zero. There is no separate
`system` partition — `system`, `system_ext`, `vendor`, `product`, `vendor_dlkm` are
logical partitions inside `super` (dynamic partitions).

## Extended layout used by this guide

The GSI needs 2,430.8 MB raw. `system_a` grows by a second extent placed in the free
area:

| Extent | Sectors | Size | Physical start |
|---|---:|---:|---:|
| 0 (unchanged) | 1,307,328 | 638.34 MB | sector 2048 (1 MB) |
| 1 (new) | 3,672,064 | 1,793.00 MB | sector 5,875,712 (2,869 MB) |
| **total** | 4,979,392 | **2,431.34 MB** | |

The resulting metadata blob is `artifacts/super_meta_new.bin` (1,128 bytes; header 256
+ tables 872) and is validated by Android's own `lpdump`:

```
Slot 0:
Metadata version: 10.2
Metadata size: 1128 bytes
Metadata max size: 65536 bytes
Metadata slot count: 3
Header flags: virtual_ab_device
Partition table:
------------------------
  Name: system_a
  Group: group_unisoc_a
  Attributes: readonly
  Extents:
    0 .. 1307327 linear super 2048
    1307328 .. 4979391 linear super 5875712
```

After the extension `super` still has 938 MB free.

## How to find these numbers yourself

`scripts/parse_super_meta.py <4 MB head dump of super>` prints geometry, partitions,
extents and free space. See [05-super-metadata.md](05-super-metadata.md) for how to read
just the first 4 MB of `super`.
