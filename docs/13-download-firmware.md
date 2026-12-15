# 13 — Download the firmware

The finished `super` image and the signed stock boot image are attached to the GitHub
release:

**https://github.com/PawelKowalsky/acepad-a145-2024-lineageos-gsi/releases/tag/v1.0-lineageos-23.2-gapps**

| Asset | Size (bytes) | What it is |
|---|---:|---|
| `super_new23g.img.part0` | 2,000,000,000 | first third of `super_new23g.img` |
| `super_new23g.img.part1` | 2,000,000,000 | … |
| `super_new23g.img.part2` | 1,872,025,600 | … last third |
| `boot_stock_clean.img` | 67,108,864 | stock `boot_a`, re-signed (see [12](12-root-and-avb-signing.md)) |
| `SHA256SUMS` | small | checksums |

GitHub limits one release asset to 2 GiB, which is why `super` is split into three
parts. **One full image:**

| | |
|---|---|
| file | `super_new23g.img` |
| size | 5,872,025,600 bytes |
| sha256 | `5432e0c527b051d1a3750881a753461e17a37e1b5161a7efe22a5021d61bc35f` |
| contains | LineageOS **23.2-20260524-GAPPS-EXT4-GSI** (Android 16 QPR2, patch 2026-05-01) in `system_a` (6 extents, 3,446,353,920 bytes) + the stock `system_ext`/`vendor`/`product`/`vendor_dlkm` from the tested Acepad A145-2024 + liblp metadata (`super_head_new23g.bin`) |
| metadata slot 0 | md5 `0400efdfda76df704aa3cf3f7bece3f5` (read-back value after a correct flash) |

`boot_stock_clean.img` sha256:
`ca209df3f4a158d5722e08cc778470df89c9f0d7e8ec93c211f003fa4dbd5640`

## 1. Reassemble and check

```
cat super_new23g.img.part0 super_new23g.img.part1 super_new23g.img.part2 > super_new23g.img
sha256sum -c SHA256SUMS            # super_new23g.img and boot_stock_clean.img: OK
```

or, with verification:

```
python3 scripts/reassemble_release.py /path/to/downloads
```

## 2. Before you flash — the image alone is not enough

This `super` image only works on an Acepad A145-2024 whose **bootloader is already
unlocked and whose `vbmeta` has `verity 0`**. Both are one-time steps described in this
repo:

1. [04 — BootROM access and bootloader unlock](04-bootloader-unlock.md) — the unlock
   also wipes all user data;
2. [06 — step 4](06-install-gsi.md) — `spd_dump … verity 0` (sets
   VERIFICATION_DISABLED in `vbmeta_a`; without it the device refuses the modified
   system);
3. [07 — Restore stock](07-restore-stock.md) — **make your own partition dumps first.**
   There is no stock firmware from Acepad; your dumps are the only way back. The
   release is no substitute: it contains the vendor parts of the tested device, not a
   complete factory image.

> Different white-label tablets on the same SoC can share the model name with different
> panels. This image was taken from one Acepad A145-2024; flashing it to a different
> device is at your own risk.

## 3. Flash

Boot the tablet into the BootROM (power off, hold VOL−, plug USB; see
[04](04-bootloader-unlock.md)) and write the image:

```
spd_dump --wait 3 --verbose 1 exec_addr 0x4ee8 \
    fdl fdl1-dl.bin 0x5000 fdl fdl2-dl.bin 0x9efffe00 exec \
    blk_size 65535 skip_confirm 1 \
    w super super_new23g.img \
    read_part super 12288 65536 check_after.bin \
    reset
```

Expected: ~2.5 minutes at ~4.75 MB/s, `Write Part Done: super`, and the read-back

```
md5(check_after.bin) = 0400efdfda76df704aa3cf3f7bece3f5
```

If it aborts with `libusb_control_transfer failed : LIBUSB_ERROR_IO`, unplug, power
cycle and do the BootROM key combination again (see
[08 — troubleshooting](08-troubleshooting.md)).

## 4. First boot

The device reboots into the Android 16 setup. The userdata of any previous system is
incompatible — if the device hangs on the boot animation, wipe userdata (recovery
factory reset; the BCB way with `spd_dump … e userdata` is described in
[11](11-android-17-attempts.md)). Everything on `/data` and `/sdcard` is lost.

After setup, if needed:

```
adb shell "cmd alarm set-timezone Europe/Berlin; settings put global auto_time_zone 1"
adb shell "settings put system screen_off_timeout 1800000; settings put global stay_on_while_plugged_in 7"
```

Play Store and Google Play services are already in `/system` (GApps build) — check with
`pm list packages | grep -E 'vending|gms|gsf'`.

## 5. If you want to start from scratch instead

The GSI itself is from MisterZtr's GSI project (SourceForge,
`LineageOS/Android 16/LineageOS-23.2-20260524-GAPPS-EXT4-GSI.7z`). With that 7z you can
rebuild the image yourself: follow [10](10-lineageos-23-gapps.md) — `lp_extents.py`
plus `compose_super_update.py` with your own `super_new23.img` base.

## 6. License / credits

* LineageOS and the GSI builds are open source (see MisterZtr/TrebleDroid credits).
* The vendor blobs in this image come from the stock firmware of the tested device.
* The documentation in this repository is CC BY-SA 4.0, the scripts MIT.
* No warranty — flashing modifies critical partitions.
