# 10 — LineageOS 23.2 with GApps (six extents)

This builds on [09](09-upgrade-lineageos-23.md). The vanilla 23.2 image there
(`23.2-20260524-VANILLA-EXT4-GSI`, 2,733,260,800 bytes) needed a third extent. The
**GApps** variant of the same release is considerably larger and needs three more
extents. Everything else — compose, verify, flash — stays the same.

| | |
|---|---|
| GSI | `LineageOS-23.2-20260524-GAPPS-EXT4-GSI.img` (MisterZtr, same release `v2026.05.24-lineage23.2`) |
| Archive | `LineageOS-23.2-20260524-GAPPS-EXT4-GSI.7z` (1,167,859,370 bytes, SourceForge) |
| Raw image | **3,446,353,920 bytes**, ext4, md5 `e492ed3cc2e3c17133f955ca85a74fe0` |
| Result | `23.2-20260524-GAPPS-EXT4-GSI`, Android 16 QPR2, patch 2026-05-01 |
| GApps | Play Store 45.7.17-31, Google Play services 25.15.32, GSF — all in `/system`, no extra flashing |

---

## 1. Extend `system_a` again: 3 → 6 extents

`lp_extents.py --extend-to` takes the previous head as input and adds **one** extent
that makes `system_a` exactly as large as the target. Every further extension is the
same call with the previous head:

```
python3 scripts/lp_extents.py super_head_new23.bin  --extend-to 2777976832 --out super_head_new24.bin
python3 scripts/lp_extents.py super_head_new24.bin  --extend-to 3122057216 --out super_head_new24b.bin
python3 scripts/lp_extents.py super_head_new24b.bin --extend-to 3446353920 --out super_head_new23g.bin
```

(Heads 24 and 24b were made while trying Android 17, see [11](11-android-17-attempts.md);
the chain shows that the tool does not care how often the layout grew.)

Result for the GApps image — six extents instead of three:

| extent | physical start | length | holds GSI bytes |
|---:|---:|---:|---:|
| 0 | 1,048,576 | 669,351,936 | 0 … 669,351,936 |
| 1 | 3,008,364,544 | 1,880,096,768 | 669,351,936 … 2,549,448,704 |
| 2 | 4,888,461,312 | 183,812,096 | 2,549,448,704 … 2,733,260,800 |
| 3 | 5,072,273,408 | 44,716,032 | 2,733,260,800 … 2,777,976,832 |
| 4 | 5,116,989,440 | 344,080,384 | 2,777,976,832 … 3,122,057,216 |
| 5 | 5,461,069,824 | 324,296,704 | 3,122,057,216 … 3,446,353,920 |
| | | **3,446,353,920** | end of data 5,785,366,528 of 5,872,025,600 |

Checksums:

| file | size | md5 |
|---|---:|---|
| `super_head_new23g.bin` (all three slots) | 4,194,304 | `6af7ca1b7463daca603087e76b131e44` |
| metadata slot 0 | 65,536 | `0400efdfda76df704aa3cf3f7bece3f5` |

## 2. Compose and verify

Base is the working vanilla 23.2 image (everything outside `system_a` is unchanged):

```
python3 scripts/compose_super_update.py \
    --src super_new23.img --out super_new23g.img \
    --head super_head_new23g.bin --gsi LineageOS-23.2-20260524-GAPPS-EXT4-GSI.img
python3 scripts/verify_gsi_in_super.py super_new23g.img super_head_new23g.bin \
    LineageOS-23.2-20260524-GAPPS-EXT4-GSI.img
```

```
meta zone md5:  d85dae37f63f86a40c034d6241908d16 head: d85dae37f63f86a40c034d6241908d16 MATCH
ext4 magic at extent0+1080: 53ef OK
logical system_a md5: e492ed3cc2e3c17133f955ca85a74fe0
expected GSI md5:      e492ed3cc2e3c17133f955ca85a74fe0
RESULT: OK
```

The resulting `super_new23g.img` is 5,872,025,600 bytes. It is the file offered for
download in the GitHub release — see [13](13-download-firmware.md).

## 3. Flash

Exactly as in [09](09-upgrade-lineageos-23.md): the BootROM watcher writes the image
with `w super super_new23g.img` and reads back the metadata slot:

```
Write Part Done: super, target: 0x15e000000, written: 0x15e000000
Read Part Done: super+0x3000, target: 0x10000, read: 0x10000
Rueckgelesen 0400efdfda76df704aa3cf3f7bece3f5
Erwartet     0400efdfda76df704aa3cf3f7bece3f5
ERFOLG
```

~2 min 35 s at the usual 4.75 MB/s. Do **not** compare the read-back with the old
`super_meta_new23_pad.bin` — the slot content changed with the new head.

## 4. After the first boot

* The device boots to the fresh LineageOS setup (the wipes that happened during the
  Android 17 experiments are described in [11](11-android-17-attempts.md) — the
  userdata that belonged to the previous system is incompatible).
* Google packages can be checked over adb:

```
$ adb shell pm list packages | grep -E 'com.android.vending$|com.google.android.gms$|com.google.android.gsf$'
package:com.google.android.gsf
package:com.android.vending
package:com.google.android.gms
$ adb shell dumpsys package com.android.vending | grep versionName
    versionName=45.7.17-31 [0] [PR] 744026385
$ adb shell dumpsys package com.google.android.gms | grep versionName
    versionName=25.15.32 (260400-748827973)
```

* Set time zone and screen timeout again (they live in `/data`):

```
adb shell "cmd alarm set-timezone Europe/Berlin; settings put global auto_time_zone 1"
adb shell "settings put system screen_off_timeout 1800000; settings put global stay_on_while_plugged_in 7"
```

* `ro.build.type` is `userdebug` but `ro.debuggable` is `0` — `adb root` does not work.
* `getprop ro.boot.verifiedbootstate` reports `green` with the patched `vbmeta_a`
  (`verity 0` set, see [09](09-upgrade-lineageos-23.md) and [12](12-root-and-avb-signing.md)).
