# 11 — Android 17 (LineageOS 24.0) attempts — why the device stays on Android 16

Android 16 QPR2 (LineageOS 23.2, build 20260524) has security patch **2026-05-01**.
Two Android 17 / LineageOS 24.0 GSIs from December 2026 (patch **2026-12-01**) were
tested and do **not** boot on this device. This chapter documents what was tried so
nobody has to repeat it.

## Builds tried

| Build | File | Raw size (bytes) | Build date | Patch | md5 of raw image |
|---|---|---:|---|---|---|
| 3Rr0rExE404/LineageOS_gsi `24.0-2026.12.09` | `system-bvN4-2026.12.09.7z` (980 MB) | 2,777,976,832 | 2026-12-09 | 2026-12-01 | `6e45a0c1214b647e9205f82acba4e345` |
| eyzner/LineageOS-GSI `lineage-24.0-20261210` | `lineage-24.0-20261210-UNOFFICIAL-EXT4-arm64_buN4.img.xz` (1.26 GB) | 3,122,057,216 | 2026-12-10 | 2026-12-01 | `1ed9e54e182b8ee0e5444e1f061b668d` |

Both are vanilla ext4, arm64, system-as-root. The eyzner build is "universal": the
setup wizard later offers Vanilla / microG / **GApps** (MindTheGapps) and a SoC choice
(Qualcomm / MediaTek / Unisoc / Other).

`ro.build.version.release=17`, `ro.build.id=CP2A.260605.016`,
`ro.build.fingerprint=google/lineage_arm64_bvN4/generic_arm64:17/…`.

## Metadata: 4 and 5 extents

Both images are larger than the 23.2 vanilla one, so the chain from
[10](10-lineageos-23-gapps.md) was continued:

* 3Rr0rExE404 24.0 → `--extend-to 2777976832` → **4 extents**
  (`super_head_new24.bin`, md5 `8395bbca…`, slot `4efd422d…`;
  new extent 3 @5,072,273,408, 44,716,032 bytes).
* eyzner 24.0 → `--extend-to 3122057216` → **5 extents**
  (`super_head_new24b.bin`, md5 `7460f613…`, slot `597e7c85…`;
  new extent 4 @5,116,989,440, 344,080,384 bytes).

Compose + verify were clean in both cases (`RESULT: OK`; logical md5 = GSI md5).

## Result: bootloader fastboot instead of Android

After flashing either image (with `verity 0` already set) the device does **not** boot:

* the USB ID changes to **`18d1:4ee0` — "Google Inc. Nexus/Pixel Device (fastboot)"**
  (instead of the Android device `18d1:4ee8` / `1782:d001`);
* `fastboot devices` lists `A145… fastboot`, but `fastboot getvar all` returns nothing
  (`all: `) — this U-Boot's fastboot is not usable;
* `fastboot reboot` just lands back in fastboot;
* a normal power cycle (power 15 s → power on) again ends in fastboot.

## Control test: the metadata is not the problem

To separate "4 extents are broken" from "Android 17 does not boot", a control image
was built: **4-extent head + the known-good LineageOS 23.2 vanilla image**.

```
python3 scripts/compose_super_update.py --src super_new23.img --out super_test24head.img \
    --head super_head_new24.bin --gsi LineageOS-23.2-20260524-VANILLA-EXT4-GSI.img
```

The capacity of the 4-extent layout (2,777,976,832) is 44,716,032 bytes larger than
the 23.2 image (2,733,260,800). `verify_gsi_in_super.py` therefore prints `FAILED`
(expected: it hashes the whole capacity against the shorter GSI). Hashing only the
first 2,733,260,800 bytes gives the correct `624954396e01ab1a029f25951b187eb6`.

Flashed → **boots normally** (`boot_completed=1`, `23.2-20260524-VANILLA-EXT4-GSI`).
So extents and metadata are fine — the Android 17 system image does not come up on
this vendor.

## Data wipe does not help

The userdata from 23.2 was wiped before a second test of the eyzner image. There is a
convenient way to trigger the factory wipe through BootROM: in this `spd_dump` fork
`e userdata` is **special-cased**:

```
erase_partition("userdata"):
    write misc @0     = "boot-recovery" + "recovery\n--wipe_data\n"   (BCB boot command)
    erase partition   = "persist"                                    ("Erase Part Done: persist")
```

The recovery then shows the "Erasing…" spinner, wipes, and reboots. (The log line
`Erase Part Done: persist` and `Write Part Done: misc` are therefore correct and not
an accidental erase.)

After the wipe and another boot attempt the device still ended in fastboot → the data
partition is not the cause either.

## Diagnosis

* The `uboot_log` (see [12](12-root-and-avb-signing.md)) shows `avb_slot_verify() …
  avb slot verify OK!` even for the modified system — the AVB side is not refusing.
* The GSI brings VNDK snapshots for 31–34 (Android 12–14 vendors), so the vendor API
  level (31) is in principle still covered. Nevertheless two independent LineageOS
  24.0 builds (different maintainers, different patch sets: TrebleDroid vs.
  RestlessOS/TrebleDroid) fail identically.
* Practical conclusion: **stay on Android 16 (LineageOS 23.2)**. The security patch of
  that build is 2026-05-01; vendor (Android 12, 2022-10-05) and kernel (5.4.161, 2023)
  stay as they are anyway.

## Files left over on the build host (not in the repo)

| file | size | notes |
|---|---:|---|
| `super_head_new24.bin` | 4,194,304 | 4 extents, md5 `8395bbca…` |
| `super_head_new24b.bin` | 4,194,304 | 5 extents, md5 `7460f613…` |
| `super_new24.img` / `super_new24b.img` | 5,872,025,600 | built, flashed, did not boot → deleted later |
