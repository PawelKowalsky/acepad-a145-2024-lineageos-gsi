# 03 — Android Verified Boot (AVB) analysis

This chapter explains why a changed `system` does not boot on the locked
device, and why unlocking changes that.

## AVB chain on this device

```
vbmeta_a                       SHA256_RSA4096  pubkey sha1 9c73f9cc…  (OEM)
├─ chain: boot                pubkey sha1 a2e1f401…  (hash footer, rollback loc 1)
├─ chain: vendor_boot         pubkey sha1 7e6374c3…  (hash footer, rollback loc 13)
├─ chain: dtbo                pubkey sha1 a2e1f401…  (rollback loc 6)
├─ chain: vbmeta_system       pubkey sha1 7f9a5ad8…  (rollback loc 2)
├─ chain: vbmeta_system_ext   pubkey sha1 84b95d73…  (rollback loc 3)
├─ chain: vbmeta_vendor       pubkey sha1 008896e4…  (rollback loc 4)
└─ … further chain partitions (product, odm, pm_sys, l_modem, …)

vbmeta_system_a                SHA256_RSA4096  pubkey sha1 7f9a5ad8…
└─ Hashtree descriptor
     Partition Name: system
     Image Size:     658710528 bytes
     Tree Offset:    658710528
     Tree Size:      5193728
     Data Block Size: 4096, Hash Block Size: 4096, FEC roots 2
     Salt:        1260dbdd06e54523892e9e22cb79495ad69e9223e98399c08a5f476dadc6d477
     Root Digest: c3d3d17146bf9ffae6596bc5e0e3683d9966fba0056c52f61825bc49f678ac02
```

`system` is bound to its content by a **dm-verity hashtree** stored in `vbmeta_system`,
which is itself signed by the OEM RSA4096 key. Any replacement of `system` breaks that
hash.

The GSI carries its own AVB footer:

```
Footer version 1.0, VBMeta size 1728, Algorithm SHA256_RSA2048
Public key (sha1) cdbb77177f731920bbe0a0f94f84d9038ae0617d   ← AOSP testkey_rsa2048
```

`cdbb7717…` is the well-known **AOSP test key**, not the OEM key and not Google's GSI
keys. The stock fstab mentions

```
avb_keys=/avb/q-gsi.avbpubkey:/avb/r-gsi.avbpubkey:/avb/s-gsi.avbpubkey
```

for the `/system` entries (both the `erofs` and the `ext4` line), but those key files do
not exist anywhere in `boot` or `vendor_boot` ramdisks on this device — the GSI key
path is simply not provisioned. So AVB rejects the GSI either way.

## fstab (vendor_boot_a → first_stage_ramdisk/fstab.m107_9863a_64_s)

```
system     /system     erofs ro wait,avb=vbmeta_system,logical,first_stage_mount,avb_keys=…,slotselect
system     /system     ext4  ro,barrier=1 wait,avb=vbmeta_system,logical,first_stage_mount,avb_keys=…,slotselect
system_ext /system_ext erofs ro wait,avb=vbmeta_system_ext,logical,first_stage_mount,slotselect
vendor     /vendor     erofs ro wait,avb=vbmeta_vendor,logical,first_stage_mount,slotselect
product    /product    erofs ro wait,avb=vbmeta_product,logical,first_stage_mount,slotselect
vendor_dlkm /vendor_dlkm ext4 noatime,ro,errors=panic wait,avb=vbmeta_vendor,logical,first_stage_mount,slotselect
/dev/block/by-name/metadata /metadata ext4 nodev,noatime,nosuid,errors=panic wait,formattable,first_stage_mount,check
```

Two entries for `/system`: **the second one accepts ext4** — so an ext4 GSI can mount.
(The stock system itself is EROFS: magic `0xe0f5e1e2` at offset 1024.)

## Attempt 1 — locked bootloader, `verity 0`

`spd_dump` has a command `verity 0` (`dm_disable`) that writes one byte at offset
`0x7B` of `vbmeta` (the low byte of the `flags` field at `0x78`, big-endian:
`HASHTREE_DISABLED = 0x1`). After that, a modified `vbmeta_a` is on the device without
being re-signed.

Result: **no boot**. From the U-Boot log (`uboot_log` partition):

* with the original `vbmeta_a` the log contains 8 lines `g_sprd_vboot_cmdline is
  androidboot.vbmeta.device=… androidboot.veritymode=enforcing`;
* after setting the flag the log contains **zero** `androidboot.…` lines.

avb_slot_verify (`libavb`) aborts before building the kernel command line when the
vbmeta signature is invalid. Without `androidboot.*` arguments first stage init cannot
mount the dynamic partitions and the device loops on the boot logo.

The only correct fix would be to re-sign the modified `vbmeta_a` with the OEM RSA4096
key (sha1 `9c73f9cc…`) — we do not have that key. (Note: the leaked Unisoc/AOSP
test key `rsa4096_vbmeta.pem` has pubkey sha1 `2597c218…`; this OEM uses its own key.)

## Attempt 2 — after unlocking the bootloader

The bootloader unlock (see [04-bootloader-unlock.md](04-bootloader-unlock.md)) changes the
boot display to

> `lock flag is unlocked, skip verify`

and the properties to `ro.boot.verifiedbootstate=orange`, `ro.boot.flash.locked=0`,
`ro.boot.vbmeta.device_state=unlocked`.

On an unlocked SC9863A device a modified `vbmeta` **is accepted** (reported for a ZTE
Blade A51 in issue #78 and reproduced here): after `verity 0` the kernel command line is
generated again with `veritymode=disabled`, and the GSI boots.

Sequence that works:

```
spd_dump … exec w super super_new.img verity 0 reset
```

## Diagnostics

The `uboot_log` partition is the key source when a flash does not boot:

```
spd_dump … exec read_part uboot_log 0 4194304 uboot_log.bin
strings -n 3 uboot_log.bin | grep -iE "avb|cmdline|veritymode|abnormal|boot_reason"
```

Interesting lines in a healthy unlocked boot:

```
avb_slot_verify.c:1609: DEBUG: avb_slot_verify() avb slot verify OK!
g_sprd_vboot_cmdline is androidboot.vbmeta.device=PARTUUID=1.0 … androidboot.veritymode=disabled
```
