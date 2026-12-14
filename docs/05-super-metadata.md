# 05 — Extending `super`: giving `system_a` room for the GSI

A GSI replaces only the `system` logical partition inside `super`. On this device
`system_a` is 638.34 MB; the LineageOS 21 `arm64_bvN` image is 2,430.8 MB raw. So the
liblp metadata is edited to give `system_a` a second extent inside the free space of
`super` (2,731 MB free starting at 2,868.94 MB).

## Step 1 — read only the head of `super`

```
spd_dump … exec blk_size 65535 path . read_part super 0 4194304 super_head.bin reset
```

4 MB is enough: geometry (offset 4096, copy at 8192) and the metadata slots (start
12288, size 65,536 each). Note that `spd_dump` writes files under their **basename in
its current directory**; `path <dir>` changes the directory.

## Step 2 — parse the metadata

```
python3 scripts/parse_super_meta.py super_head.bin
```

Output from the tested device:

```
Geometry magic 0x616c4467 struct_size=52
metadata_max_size=65536 slots=3 logical_block_size=4096

Slot 0: v10.2 header_size=256 tables=848 flags=0x1
  Blockdev super: 5600.0 MB

Partition                Size physical start  attr
system_b               0.0 MB         0.0 MB  0x1
system_ext_b           0.0 MB         0.0 MB  0x1
vendor_b               0.0 MB         0.0 MB  0x1
product_b              0.0 MB         0.0 MB  0x1
vendor_dlkm_b          0.0 MB         0.0 MB  0x1
system_a             638.3 MB         1.0 MB  0x1
system_ext_a         293.4 MB       640.0 MB  0x1
vendor_a             611.9 MB       934.0 MB  0x1
product_a           1299.3 MB      1546.0 MB  0x1
vendor_dlkm_a         22.9 MB      2846.0 MB  0x1

used up to 2868.94 MB of 5600 MB -> free 2731.1 MB from 2868.94 MB
```

liblp format (AOSP `external/avb` / `system/core/fs_mgr/liblp`):

* header at slot 12288: magic `0x414C5030`, `major/minor`, `header_size` (256),
  header checksum (SHA-256 of the 256-byte header with the checksum field zeroed),
  `tables_size`, tables checksum, then table descriptors (offset, count, entry size)
  for partitions / extents / groups / block devices and `flags`;
* partition entry: name[36], attributes, first_extent_index, num_extents, group_index;
* extent entry: num_sectors (u64), target_type (0 = linear), target_sector (u64),
  target_source.

The script reproduces the shipped metadata **byte-for-byte** when it re-serialises it —
use that as a self-check before changing anything.

## Step 3 — build the extended metadata

```
$ python3 scripts/build_super_meta.py super_head.bin super_meta_new.bin
self-check: round trip byte-identical
system_a now 638.3 MB, GSI 2548965376 bytes -> add 1793 MB at 2869 MB (free 2731 MB)
wrote super_meta_new.bin (1128 bytes)
```

What it does:

1. takes the highest used sector (2,868.94 MB) and rounds up to a 1 MB boundary
   (2,869 MB = sector 5,875,712);
2. computes the needed additional size (GSI 2,548,965,376 − 669,351,936 =
   1,879,613,440 bytes, rounded up to 1,793 MB = 3,672,064 sectors);
3. inserts a new extent for `system_a` right after its existing extent, sets
   `num_extents = 2` and shifts `first_extent_index` of all later partitions by one;
4. writes the header + tables with fresh SHA-256 checksums into all three slots.

It also verifies the result with Android's liblp parser if `lpdump` is in PATH:

```
$ lpdump super_meta_new.bin  …  or test against a sparse 5.6 GB image
```
(see `docs/02-partition-layout.md` for the expected `lpdump` output)

The validated blob for the tested device is in `artifacts/super_meta_new.bin`.

## Step 4 — write it back

Do **not** use `wof` — it dumps the whole partition first (5.6 GB) and writes it back.
`w <part> <file>` writes only the length of the file from offset 0 and does not erase
the rest. So build a 4 MB head file with the original geometry and the new metadata in
all three slots and write it with `w`:

```
python3 scripts/make_head.py super_head.bin super_meta_new.bin super_head_new.bin

spd_dump … exec blk_size 65535 w super super_head_new.bin \
     read_part super 12288 65536 check_slot0.bin reset
md5sum check_slot0.bin super_meta_new_pad.bin      # must match
```

After `reset` the device must still boot stock Android 12 — that proves the new table is
valid. `system_a` is then 2,431.3 MB in two extents.

Note: `system_a` content is still the old EROFS image; the extra space is empty until
the GSI is written.
