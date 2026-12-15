# 12 — Root attempts and AVB signing

Root was **not** achieved. This chapter documents every attempt, the AVB facts that
were measured on the way, and the signing recipe that does work (a re-signed stock
`boot` boots) — so a future attempt can start from here.

## Starting point

* Bootloader unlocked ([04](04-bootloader-unlock.md)), `verity 0` applied to
  `vbmeta` ([06](06-install-gsi.md)).
* Android 16 GSI (LineageOS 23.2 GAPPS) boots, `ro.boot.verifiedbootstate=green`.
* `ro.debuggable=0` → no `adb root`; kernel 5.4.161; stock Android 12 boot ramdisk.

## What `verity 0` does (AVB header facts)

The AVB header struct (from `avbtool.py`, network byte order):

```
0x00 magic "AVB0"        0x04 version major/minor  0x0c auth block size
0x14 aux block size      0x1c algorithm            0x20 hash off/size
0x30 signature off/size  0x40 public key off/size  0x50 public key metadata off/size
0x60 descriptors off/size  0x70 rollback_index     0x78 flags (u32, big-endian)
0x7c rollback_index_location  …
```

`spd_dump … verity 0` writes the single byte `0x01` at offset **0x7B** — the last byte
of the big-endian `flags` field → **flags = 1 = VERIFICATION_DISABLED**
(`AVB_VBMETA_IMAGE_FLAGS_VERIFICATION_DISABLED`). That is why the modified `vbmeta_a`
(the edit breaks its signature) is still accepted: the flag tells AVB not to verify.

The `uboot_log` confirms it: after all the `load_and_verify_vbmeta()` messages comes

```
avb_slot_verify() … not alllow verification error
avb_slot_verify() avb slot verify OK!
```

## The stock `boot` partition

`boot_a` was never modified by the GSI steps; a dump from the backup is used for
every experiment. Parsed with `magiskboot unpack` and `avbtool`:

| item | value |
|---|---|
| boot image header | v4 (`OS_VERSION 12.0.0`, `OS_PATCH_LEVEL 2022-10`, page 4096) |
| kernel | 38,572,544 bytes |
| ramdisk | 2,353,635 bytes, `lz4_legacy` |
| data ends | 40,939,520 |
| vbmeta inside the boot image | at 40,939,520, 2,304 bytes (header 256 + auth 576 + aux 1472) |
| public key sha1 | `a2e1f401f53930773a849f73c9951c4e0b2739e9` (= chain descriptor "boot" in `vbmeta_a`) |
| rollback index | 0 |
| hash descriptor | image size 40,939,520, salt `958de05d5abff3bd266bdc4dfd933851ad9fe184a8028cd96fb024fc5ddc0517` |
| props | `com.android.build.boot.fingerprint=Acepad/A145/A145:12/SP1A.210812.016/SD100003:user/release-keys`, `com.android.build.boot.os_version=12` |
| partition size | 64 MiB = 67,108,864 bytes |

## Magisk attempts

The Magisk app was not needed: its patcher is a shell script plus binaries inside the
APK, and the binaries exist for x86_64 as well (handy on a PC) — but the **target-side
binaries must be arm64**:

| APK path | use |
|---|---|
| `lib/arm64-v8a/libmagiskboot.so` | `magiskboot` |
| `lib/arm64-v8a/libmagiskinit.so` | `magiskinit` (replaces `/init` in the ramdisk) |
| `lib/arm64-v8a/libmagisk64.so` | `magisk64` (v26; v28+/v31 call it `libmagisk.so`) |
| `lib/armeabi-v7a/libmagisk32.so` | `magisk32` (needed by v26) |
| `assets/boot_patch.sh`, `assets/util_functions.sh`, `assets/stub.apk` | patcher script and stub app |

The patcher ran **on the device** via `adb shell` (no root needed):

```
cd /data/local/tmp/m
./busybox sh boot_patch.sh boot.img          # ARM64 binaries, real device environment
```

with `BOOTMODE=true` (v31.1 / v28.1) or `BOOTMODE=false` + `KEEPVERITY=true`
`KEEPFORCEENCRYPT=true PATCHVBMETAFLAG=false RECOVERYMODE=false LEGACYSAR=false`
(v26.4, as recommended in the ZTE Blade A51 guide). Output: `new-boot.img`, 56,504,320
bytes; the patcher config is stored in the ramdisk as `.backup/.magisk`:

```
KEEPVERITY=true
KEEPFORCEENCRYPT=true
RECOVERYMODE=false
PREINITDEVICE=mmcblk0p52      # v31/v28.1 with BOOTMODE=true
```

`mmcblk0p52` turned out to be the **cache** partition (`/dev/block/by-name/cache →
mmcblk0p52`) — harmless (Magisk normally uses cache for preinit).

### Results

| # | Magisk | patch mode | AVB signature on boot | flash → result |
|---|---|---|---|---|
| 1 | v31.1 | offline on PC with **x86_64** binaries (mistake) | none | bootloop |
| 2 | v31.1 | on-device, arm64, `BOOTMODE=true` | none | bootloop (fast flashing logo) |
| 3 | v28.1 | on-device, arm64, `BOOTMODE=true` | none | bootloop |
| 4 | v26.4 | on-device, arm64, `BOOTMODE=false`, KEEPVERITY/KEEPFORCEENCRYPT=true | **signed** (see below) | hangs on the boot logo, device drops to BootROM |
| 5 | v31.1 | on-device, arm64 | signed | not flashed (stopped by the owner) |

Notes:

* #1 was a plain mistake: the `x86_64` `libmagiskinit.so` (209 KB) ends up as `/init`
  of an ARM64 ramdisk — the arm64 one is 184 KB. Compare sizes if in doubt.
* The three `Failed to patch` lines while patching are normal: they are the optional
  kernel/DTB hex patches, not applied here (`KEEPVERITY=true` keeps `fstab` untouched).
* `magiskboot repack` does not carry the AVB vbmeta into the repacked image
  (`AVB0` is gone from `new-boot.img`); the image has to be signed afterwards.

## Re-signing the boot image (the part that works)

The unlocked Unisoc bootloader accepts a boot image whose **AVB footer is valid** even
if it is signed with a different key than the factory one. The community uses the
public test keys that **TomKing062** publishes in
`vendor_sprd_proprietories-source_packimage/sign_image/config-unisoc` (mirrored e.g.
in `Vicemi/zte-blade-a51-revival/firma/`):

| key | file | public key sha1 |
|---|---|---|
| boot | `rsa4096_boot.pem` | `ea410c1b46cdb2e40e526880ff383f083bd615d5` |
| vbmeta | `rsa4096_vbmeta.pem` | `2597c218aae470a130f61162feaae70afd97f011` |

Recipe (AVB footer on a 64 MiB partition):

```
# 1) trim the patched image to its page-aligned data end
#    (stock: 40,939,520; v31.1 patched: 40,673,280; v26.4 patched: 41,541,632)
truncate -s <data-end> boot-patched.img

# 2) add footer + vbmeta with the stock values from above
python3 avbtool.py add_hash_footer \
    --image boot-patched.img \
    --partition_name boot --partition_size 67108864 \
    --key rsa4096_boot.pem --algorithm SHA256_RSA4096 \
    --rollback_index 0 \
    --prop "com.android.build.boot.fingerprint:Acepad/A145/A145:12/SP1A.210812.016/SD100003:user/release-keys" \
    --prop "com.android.build.boot.os_version:12" \
    --salt 958de05d5abff3bd266bdc4dfd933851ad9fe184a8028cd96fb024fc5ddc0517
```

Result: a 67,108,864-byte image, vbmeta at the data end, footer (`AVBf`) at the end of
the partition. `avbtool info_image` shows `Original image size: <data-end>`.

### Verified with a re-signed stock boot

Applying exactly this to the **stock** boot data (first 40,939,520 bytes of the stock
dump) produces `boot_stock_clean.img` (sha256
`ca209df3f4a158d5722e08cc778470df89c9f0d7e8ec93c211f003fa4dbd5640`). Flashed to
`boot_a` with `spd_dump … w boot_a` → the device boots LineageOS 23.2 GAPPS normally.
So the signing path itself is sound; only the Magisk-patched content does not boot.

## The 64 MiB footer pitfall (restore recipe!)

After flashing a 64 MiB boot image, the AVB **footer at the end of the partition** is
part of the image. Writing only the 56.5 MB stock dump (`boot_a_stock.img`,
56,504,320 bytes = `read_part` length of the original) back leaves that footer in
place: it points to a vbmeta offset that now holds stock data → AVB cannot match it →
**bootloop**.

* Do **not** restore by writing the 56.5 MB dump alone after a 64 MiB experiment.
* Write `boot_stock_clean.img` (64 MiB, re-signed stock data, see above) instead —
  that is the image in the release (or rebuild it with the two commands above).

## Reading the U-Boot log

`uboot_log` (4 MiB partition at offset 0) holds the bootloader's log. Dump it in a
BROM session:

```
spd_dump … exec blk_size 65535 skip_confirm 1 read_part uboot_log 0 4194304 uboot_log.bin reset
strings -n 4 uboot_log.bin | tail -60
```

It shows the AVB verdict (`avb slot verify OK!`) and the FDL downloads. Note that
after a failed boot the SoC falls back to the BootROM (USB `1782:4d00 bcdDevice 0202`)
which does **not** answer `spd_dump` (`libusb_control_transfer failed :
LIBUSB_ERROR_IO`) until the device is power-cycled.

## Status and next options

Root is open. Candidates, in order of effort:

1. **Signed Magisk v31.1** — the patched arm64 image exists on the build host
   (`boot_v31_signed.img`, 67,108,864 bytes); it was prepared but not flashed.
2. **APatch / KernelSU** — kernel-based root; kernel 5.4 needs kallsyms/kprobes support
   in the stock kernel; untested on this device.
3. Ask in the SC9863A community (TomKing062 issues, XDA threads) with the evidence
   from this chapter — the `uboot_log` and the signing recipe shorten the way.
