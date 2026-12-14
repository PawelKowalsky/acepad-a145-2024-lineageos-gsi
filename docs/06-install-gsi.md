# 06 — Building and flashing the GSI

Prerequisites: bootloader unlocked ([04](04-bootloader-unlock.md)) and the extended metadata
in place ([05](05-super-metadata.md)).

## 1. Download and unpack the GSI

Take a LineageOS 21 GSI for **arm64 A/B** (`arm64_bvN`, vanilla, or `arm64_bgN` with
GApps — but watch the size, see below). Tested: `lineage-21.0-20261109-UNOFFICIAL-arm64_bvN.img.gz`
from Andy Yan's GSI project.

```bash
gunzip -c lineage-21.0-…-arm64_bvN.img.gz > gsi.img
ls -l gsi.img          # 2,548,965,376 bytes on the tested build
```

Check the file system: an ext4 GSI has the magic `0xef53` at offset 0x438; the fstab on
this device accepts ext4 for `/system` (see [03](03-avb-analysis.md)).

Split it at the boundary of the two extents:

```
gsi_part0   = gsi.img[0            : 669,351,936]   → goes to super + 1,048,576
gsi_rest    = gsi.img[669,351,936  : end]           → goes to super + 3,008,364,544
```

`scripts/split_gsi.py gsi.img` does that (and prints the sizes).

## 2. Preserve the used part of `super`

`w super file` writes from offset 0 for the length of the file. To change `system` and
keep `system_ext`, `vendor`, `product`, `vendor_dlkm` intact we need those bytes.
Everything from 0 to 2,869 MB (2,868.94 MB) is used; read it in chunks (the BootROM
read speed is roughly 0.6–4 MB/s; a 256 MB chunk takes about 65 s):

```
for offset in 0 268435456 536870912 … 2684354560:
    spd_dump … exec blk_size 65535 \
        read_part super <offset> <size> chunk_<offset>.bin reset
```

`scripts/dump_super.py` does this loop with resume support: after each chunk it saves
the offset to a state file; enter download mode again for the next chunk. 12 chunks
of 256 MB took about 25 minutes in total on the tested device.

Verify: sum of chunk sizes = 3,008,364,544 bytes.

## 3. Build `super_new.img` (5,872,025,600 bytes)

```
python3 scripts/build_super.py \
    --chunks  ./superdump \
    --gsi     gsi.img \
    --out     super_new.img
```

What the script does:

1. creates a file of exactly the `super` size (5,872,025,600 bytes);
2. writes the dumped used area (3,008,364,544 bytes) at offset 0 — this includes the
   extended metadata from step [05];
3. writes `gsi_part0` (669,351,936 bytes) at offset 1,048,576 (extent 0 of `system_a`);
4. writes the rest of the GSI at offset 3,008,364,544 (extent 1 of `system_a`).

Checks before flashing:

```bash
python3 scripts/verify_super.py super_new.img
#  size == 5,872,025,600
#  md5(slot at 12288, 65536) == md5(super_meta_new_pad.bin) == 64a36bda7a139ec1d2205c424aeab460
#  ext4 magic 0xef53 at 1,048,576 + 1080
#  geometry at 4096 unchanged
```

## 4. Flash it and turn verity off

```
spd_dump … exec blk_size 65535 skip_confirm 1 \
    w super super_new.img \
    verity 0 \
    reset
```

* `w super` writes all 5,872,025,600 bytes at about **42 MB/s** (≈ 2.5 minutes). Keep
  the cable connected and the battery charged.
* `verity 0` sets `HASHTREE_DISABLED` in the `vbmeta` header (byte 0x7B). On the
  unlocked bootloader this is accepted (on a locked one it would kill the kernel
  command line, see [03](03-avb-analysis.md)).

Progress messages to look for:

```
Write Part Done: super, target: 0x15e000000, written: 0x15e000000
Read Part Done: vbmeta_a+0x0, target: 0x100000, read: 0x100000
Force Write vbmeta_a Done
```

## 5. First boot

The device reboots and shows the LineageOS boot animation; the first boot takes a few
minutes. Afterwards:

```
$ adb devices
0123456789ABCDEF   device   usb:1-11 product:lineage_arm64_bvN model:TrebleDroid_vanilla

$ adb shell getprop ro.build.version.release
14
$ adb shell getprop ro.build.version.security_patch
2026-11-01
$ adb shell getprop sys.boot_completed
1
$ adb shell getprop ro.boot.verifiedbootstate
orange
```

You land on the LineageOS lock screen. No Google apps are installed (`bvN` = vanilla) —
use F-Droid and/or Aurora Store.

## Notes

* If the device does not boot: read `uboot_log` (see [03](03-avb-analysis.md)), and check
  whether `sys.boot_completed` ever becomes 1 via ADB.
* `verity 0` on a **locked** device does not work. Unlock first.
* A GApps build (`bgN`) is considerably larger than 2,431 MB; it would not fit into the
  `system_a` size used here. You would have to shrink `product_a` or extend `system_a`
  further (only 938 MB of free space remain after the GSI).
* Updating to a newer GSI later: rebuild `super_new.img` with the new `gsi.img` and flash
  it again the same way (the metadata does not change).
