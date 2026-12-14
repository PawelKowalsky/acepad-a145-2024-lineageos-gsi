# 07 — Backups and restoring stock Android

## Backups you must make (before any write)

| What | How | Size on test device |
|---|---|---|
| `super` head (geometry + metadata) | `read_part super 0 4194304 super_head.bin` | 4 MB |
| Whole used area of `super` | `scripts/dump_super.py` (12 × 256 MB) | 3,008,364,544 B |
| `system_a` (only the first extent, compressed) | `read_part super 1048576 669351936 system_a_stock.bin` | 638 MB |
| `splloader`, `uboot` | produced by `r splloader r uboot` in the unlock step | 56,852 / 889,636 B |
| `sml_a`, `trustos_a` | `read_part sml_a 0 6291456 …`, `read_part trustos_a …` | 1 + 6 MB |
| `vbmeta_a`, `vbmeta_system_a`, `vbmeta_vendor_a`, `vbmeta_system_ext_a`, `vbmeta_product_a`, `vbmeta_odm_a` | `read_part … 1048576` each | 6 MB |
| `misc`, `miscdata`, `prodnv`, `proinfo`, `persist`, `metadata` | `read_part …` | |
| `boot_a`, `vendor_boot_a`, `dtb_a`, `dtbo_a` | `read_part …` | |

`r all_lite` dumps nearly everything (skips inactive slots, cache, userdata) but at
0.6–4 MB/s a full dump takes a long time; at minimum secure the table above.

There is **no stock firmware package** for the A145-2024 on the internet. Your own
dump is the only way back to factory Android.

## Restoring stock Android 12

You need: `super_head.bin` (the original 4 MB head with the original metadata!),
`system_a_stock.bin` (638.34 MB), and `verity 1` (clears the HASHTREE_DISABLED byte in
all vbmeta partitions).

```bash
python3 - <<'EOF'
head = open("super_head.bin","rb").read(1048576)      # geometry + original metadata
sysa = open("system_a_stock.bin","rb").read()          # 669,351,936 bytes
open("super_restore.img","wb").write(head + sysa)      # 670,400,512 bytes
EOF

spd_dump … exec blk_size 65535 skip_confirm 1 \
    verity 1 \
    w super super_restore.img \
    reset
```

`w super` writes only the first 670,400,512 bytes: the original metadata (making
`system_a` a single 638 MB extent again) plus the original EROFS system. All other
logical partitions (`vendor`, `product`, …) were never changed by this guide.

The bootloader stays **unlocked** after this (shown as `orange`). There is no supported
way to re-lock it on this device; if you want to go back to a fully locked state you
would have to restore `splloader`, `uboot`, `trustos_a` from the earliest backups and
revert `miscdata` — untested here and not recommended.

## Restoring the unlock state (if you ever need to redo the unlock)

The unlock overwrites the `splloader` partition with the stock SPL and `uboot` with the
stock U-Boot; the unlock flag lives in `miscdata` (set by `misc-wipe.bin`). Running the
unlock sequence from [04](04-bootloader-unlock.md) again is safe and idempotent.

## If the device does not boot after a bad flash

1. The BootROM (`1782:4d00`, `bcdDevice 2.02`) is in the SoC and reachable regardless of
   what is in the flash, as long as the device powers up. Hold **Power 10 s**, then
   **Volume Down + plug USB**.
2. Boot the exploit in `spd_dump` (`exec_addr 0x4ee8` + the FDL files) and use `w`
   to restore the partitions from your dump.
3. If `splloader` is empty and the device only shows `1782:4d00` without reaction:
   that is the BootROM waiting — run `spd_dump` and write `splloader` from backup
   (`w splloader splloader.bin`).
