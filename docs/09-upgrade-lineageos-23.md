# 09 — Upgrading to LineageOS 23.2 (Android 16 QPR2)

This chapter continues from [06](06-install-gsi.md). It assumes the bootloader is
unlocked, `verity 0` is already written to `vbmeta` and a working LineageOS 21 GSI
sits in `super`.


> **Later chapters:** [10](10-lineageos-23-gapps.md) — the GApps variant (six extents);
> [11](11-android-17-attempts.md) — Android 17 / LineageOS 24.0 does not boot here;
> [12](12-root-and-avb-signing.md) — root attempts and AVB signing;
> [13](13-download-firmware.md) — firmware download.

Tested with:

| | |
|---|---|
| GSI | `LineageOS-23.2-20260524-VANILLA-EXT4-GSI.img` (MisterZtr, LineageOS 23.2) |
| Source | `MisterZtr/LineageOS_gsi`, release `v2026.05.24-lineage23.2` (7z download from SourceForge) |
| Raw image | 2,733,260,800 bytes, ext4, md5 `624954396e01ab1a029f25951b187eb6` |
| Result | boots, `ro.lineage.version=23.2-20260524-VANILLA-EXT4-GSI`, `sys.boot_completed=1` |
| System patch level | **2026-05-01** |

> **Mind the patch level.** This particular 23.2 build is older than the LineageOS 21
> build from the previous chapter (build 20261109, patch 2026-11-01). A newer Android
> version does not automatically mean a newer security patch — check
> `ro.build.version.security_patch` of the exact build before flashing. Newer 23.2 and
> 24.0 (Android 17) GSI builds with November/December 2026 patches exist; see
> [Security status](#security-status-december-2026) at the end of this file.

---

## 1. The size problem — a third extent for `system_a`

The LineageOS 21 layout that is currently on the device uses **two** extents for
`system_a`:

| extent | physical start | length | holds GSI bytes |
|---:|---:|---:|---:|
| 0 | 1,048,576 | 669,351,936 | 0 … 669,351,936 |
| 1 | 3,008,364,544 | 1,880,096,768 | 669,351,936 … 2,549,448,704 |

`system_a` therefore has 2,549,448,704 bytes of capacity, and the last physical byte
in use is at `3,008,364,544 + 1,880,096,768 = 4,888,461,312` (≈ 4662.0 MB of a 5600 MB
`super`).

The LineageOS 23.2 image is 2,733,260,800 bytes — **183,812,096 bytes more** than the
slot can hold. There is enough free space at the end of `super`, so the metadata is
extended by one more extent (359,008 sectors):

```
new extent: start 4,888,461,312 (already 4096-aligned)  length 183,812,096
after that: system_a ends at 5,072,273,408 of 5,872,025,600  (≈ 4837.3 of 5600 MB)
```

### How the metadata is changed

Work on the 4 MB head dump (`super_head_new.bin`, the one that is already on the device).

```
liblp 10.2, geometry at offset 4096, slot 0 at offset 12288 (3 slots: 12288, 77824, 143360)
partition entry (32 bytes): name[36] attributes first_extent_index num_extents group_index
extent entry   (24 bytes): num_sectors (u64) target_type (u32) target_sector (u64) target_source (u32)
```

Steps:

1. parse the slot (`scripts/lp_extents.py HEAD` prints all partitions and their extents);
2. insert the new extent right **after** the two existing `system_a` extents;
3. `num_extents` of `system_a` 2 → 3; increment `first_extent_index` for every partition
   listed after it (`system_ext_a`, `vendor_a`, `product_a`, `vendor_dlkm_a` — the `_b`
   partitions have `num_extents = 0` but their indices move too);
4. rebuild header + tables, recompute the two SHA-256 checksums (tables at header
   offset 48, header at offset 12), pad the slot to 65,536 bytes with zeros;
5. write the same padded blob to **all three** metadata slots (12288, 77824, 143360) in
   the 4 MB head file.

`scripts/lp_extents.py HEAD --extend-to 2733260800 --out new_head.bin` does exactly
that and prints the old and new extent table:

```
extent0: offset=1048576    len=669351936
extent1: offset=3008364544 len=1880096768
extent2: offset=4888461312 len=183812096
summe 2733260800
```

Checksums of the tested build:

| file | md5 |
|---|---|
| `super_head_new23.bin` (4 MB head, all 3 slots) | `ba4729a2b208f93d0b5820b7560418f4` |
| `super_meta_new23_pad.bin` (slot 0, 65,536 B) | `2b0d1e7fd438a388f40afdd69e6a1175` |

> The md5 of the **whole** 4 MB head is changed once the GSI is written into it,
> because extent 0 starts at 1,048,576 — i.e. inside the 4 MB head file. Only the
> metadata area (the first ~200 KB, or the first 1 MB comfortably) must still match.
> Compare `md5(head[0:1048576])` if you want a whole-file check.

---

## 2. Compose `super_new23.img` locally

You do not need to read `super` from the device again. The file `super_new.img` you
built in [06](06-install-gsi.md) is the complete, working 5,872,025,600-byte image of
the previous state (metadata + LineageOS 21 + stock vendor/product/…).

```
copy  super_new.img  →  super_new23.img            (5,872,025,600 bytes)
write super_head_new23.bin (4 MB) at offset 0
write gsi.img[0              :   669,351,936] at 1,048,576      (extent 0)
write gsi.img[669,351,936    : 2,549,448,704] at 3,008,364,544  (extent 1)
write gsi.img[2,549,448,704  : 2,733,260,800] at 4,888,461,312  (extent 2)
```

Everything else in the image (vendor, product, system_ext, vendor_dlkm …) is untouched.

`scripts/compose_super_update.py` does this (8 MB buffer). Verify afterwards with
`scripts/verify_gsi_in_super.py super_new23.img gsi.img`:

```
meta zone md5: 7dd7b66f4723b3e822dfc6f75e3f850b == head  MATCH
logical system_a md5: 624954396e01ab1a029f25951b187eb6
expected GSI md5:     624954396e01ab1a029f25951b187eb6  OK
```

(the "logical" md5 is computed by reading the three extents one after the other — that
is exactly what `dm-linear` gives Android to mount as `/system`.)

Sanity check: the ext4 superblock magic `53 ef` at extent 0 + 1080 bytes. Extents 1 and
2 contain the rest of the filesystem and therefore have **no** magic at their start.

---

## 3. Flash

Same BootROM flow as before (down button + plug → `1782:4d00 bcdDevice=0202`). The BROM
is only visible for a moment after plugging; a watcher that arms on "device was absent"
and fires on the next fresh `0202` is more reliable than racing it by hand
(`scripts/write_super_watcher.py`).

```
spd_dump --wait 3 --verbose 1 exec_addr 0x4ee8 \
    fdl fdl1-dl.bin 0x5000 fdl fdl2-dl.bin 0x9efffe00 exec \
    blk_size 65535 skip_confirm 1 \
    w super super_new23.img \
    read_part super 12288 65536 check_after.bin \
    reset
```

Measured on the tested device:

* 18:42:03 → 18:44:42, **≈ 2 min 40 s** for 5.87 GB (the progress bar shows ~4.75 Mb/s
  and 100 % after the first extent — let it run); `Write Part Done: super`.
* read-back of 65,536 bytes at 12288 → md5 `2b0d1e7fd438a388f40afdd69e6a1175` = the new
  slot 0 → success. Do **not** compare against the old `super_meta_new_pad.bin`.
* The device resets once `reset` is sent.

Notes:

* `verity 0` is **not** needed again — `vbmeta_a` already has `HASHTREE_DISABLED` from
  step [06](06-install-gsi.md). Writing it again is harmless but costs a vbmeta read/write.
* First BROM attempt can fail with `libusb_control_transfer failed : LIBUSB_ERROR_IO`
  and the device drops to `bcdDevice 24.16` (Gadget Serial). Unplug, do the BROM dance
  again — the watcher waits for it.

---

## 4. First boot — **userdata must be wiped**

LineageOS 23.2 does **not** boot on the userdata that LineageOS 21 had encrypted. After
the flash the device hangs at the boot animation until the userdata partition is
formatted (factory wipe).

Do it in the recovery — either the recovery's *Factory reset → Format data* or:

```
adb shell "recovery --wipe_data"        # or the recovery menu
# from the host: adb wait-for-device; adb shell "twrp/... wipe"
```

What happens as a consequence:

* **everything on `/data` and `/sdcard` is gone** — installed apps, downloads, KOReader
  settings, time zone, screen settings;
* plan for this: apps are best reinstalled from the APKs you kept elsewhere
  (F-Droid, Emby, NewPipe, KOReader, children's games, …).

After the wipe the device boots into the Android 16 setup, `sys.boot_completed=1`:

```
$ adb shell getprop ro.lineage.version
23.2-20260524-VANILLA-EXT4-GSI
$ adb shell getprop ro.build.version.release
16
$ adb shell getprop ro.build.id
BP4A.251205.006
$ adb shell getprop ro.build.version.security_patch
2026-05-01
```

### Things to set again after the wipe

| Setting | How |
|---|---|
| Time zone (comes up as `Pacific/Midway`) | `adb shell cmd alarm set-timezone Europe/Berlin && adb shell settings put global auto_time_zone 1` |
| Screen timeout (default 60 s) | `adb shell settings put system screen_off_timeout 1800000` |
| Keep screen on while charging | `adb shell settings put global stay_on_while_plugged_in 7` |
| ADB on a Linux host | the device now enumerates as **`1782:d001` ("Unisoc Phone")** — see below |
| Wi-Fi | re-connects from the saved network once you enter the password |

**ADB after the upgrade.** Unlike stock/LineageOS 21 (`18d1:4ee8`), Android 16 shows up
as vendor `1782`, product `d001`. On Ubuntu the udev rules for `1782` may not give the
desktop user access:

```
$ adb devices
A145…   no permissions (missing udev rules? …)
```

Fix quickly: `sudo chmod 666 /dev/bus/usb/001/0xx`, restart the adb server, and confirm
the "Allow USB debugging?" dialog on the tablet. `ro.debuggable` is `0` on this build
(`adb root` is not available).

---

## 5. Rollback

`super_new.img` (the LineageOS 21 image of [06](06-install-gsi.md), unchanged, incl. its
two-extent metadata) is the way back:

```
spd_dump … exec blk_size 65535 skip_confirm 1 w super super_new.img reset
```

Then wipe userdata again (the encryption keys of the two systems are incompatible in
both directions). `super_head_new.bin` and `super_meta_new_pad.bin` belong to that image.

---

## Security status (December 2026)

| Layer | Version on the device | Can it be updated? |
|---|---|---|
| Android system (GSI) | LineageOS 23.2, patch **2026-05-01** | yes — flash a newer GSI |
| Vendor (HALs, drivers, firmware) | stock Android 12, build JUN 2023, patch level 2022-10-05 | **no** — no sources, no Acepad firmware |
| Kernel | 5.4.161, built 2023-06-14 | **no** — no Unisoc kernel source |
| Verified boot | off: bootloader unlocked, `verity 0` (orange state) | no |

Consequences to be aware of:

* **Vendor and kernel are frozen at 2022/2023.** No GSI can change that. Treat the
  device as a home/media/kids tablet, not as a device for banking or password managers.
* A newer GSI raises the *system* patch level only.
* Because the GSI build dates vary strongly, always look at `ro.build.version.security_patch`
  of the exact build. The LineageOS 21 build we ran before (2026-11-09) was newer-patched
  (2026-11-01) than the 23.2 build above (2026-05-01). A newer Android version is not
  automatically a security update.

Newer GSI options that existed in December 2026 (not tested on this device yet):

| GSI | Android | Patch | Notes |
|---|---|---|---|
| LineageOS 24.0 GSI (3Rr0rExE404, 24.0-2026.12.09) | 17 | 2026-12 | EXT4 `arm64_bvN4`; dirty flash from 23.2 supported per release notes |
| LineageOS 24.0 GSI (eyzner, 24.0-20261210) | 17 | 2026-12-01 | ext4/erofs, vanilla/microG/GApps chosen in setup wizard |
| LineageOS 24.0 arm64 GSI (official LineageOS build, 20261205) | 17 | 2026-12 | from the LineageOS arm64 GSI channel |
| LineageOS 23.2 (LineageOS), PixelOS, RisingOS, crDroid, Evolution X | 16/17 | Nov–Dec 2026 | other feature sets |

Whether a 24.0 (Android 17) image still fits into `super` must be checked again with the
same arithmetic as section 1: compare the raw image size with the 2,733,260,800 bytes
`system_a` has now, and add a fourth extent (or enlarge extent 2) if needed — roughly
1.1 GB of `super` remain unused.

---

## Files and checksums (tested build)

| File | Size (bytes) | md5 |
|---|---:|---|
| `LineageOS-23.2-20260524-VANILLA-EXT4-GSI.img` | 2,733,260,800 | `624954396e01ab1a029f25951b187eb6` |
| `super_head_new23.bin` | 4,194,304 | `ba4729a2b208f93d0b5820b7560418f4` |
| `super_meta_new23_pad.bin` | 65,536 | `2b0d1e7fd438a388f40afdd69e6a1175` |
| `super_new23.img` | 5,872,025,600 | — (verified per extent) |
| `super_new.img` (LineageOS 21, rollback) | 5,872,025,600 | — |
| GSI download archive `.7z` | 922,022,276 | — |
