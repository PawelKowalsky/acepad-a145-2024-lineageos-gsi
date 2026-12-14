# 08 — Troubleshooting and pitfalls

Everything below was hit on real hardware while producing this guide.

## BootROM / USB

| Symptom | Explanation | What to do |
|---|---|---|
| `1782:4d00` with `bcdDevice 24.16`, `Product: Gadget Serial` | the **secondary bootloader** gadget, not the BootROM | power off, hold **Volume Down**, plug USB, keep holding 10 s |
| `bcdDevice 2.02`, empty strings | the real BootROM | good |
| `LIBUSB_ERROR_TIMEOUT` on every transfer while the device is visible | BootROM idle timeout (~2 min) | replug, retry within the window |
| `LIBUSB_ERROR_BUSY` | another `spd_dump`/watcher is holding the interface | `pgrep spd_dump`, kill it, retry |
| device disappears, descriptor `error -110` / `-71` | bad cable or contact | other cable, rear USB port on a desktop, hold the plug straight |
| device enumerates as `24.16` for a few seconds then vanishes | boot loop (battery too low, or broken boot) | charge to >20 %, then re-enter BootROM |
| nothing on USB at all while the logo shows | the kernel never came up | normal for a broken boot — power off and use Volume Down to force BootROM |

## spd_dump pitfalls

| Symptom | Cause |
|---|---|
| `CHECK_BAUD FAIL` / `wrong command or wrong mode detected` after `EXEC FDL1` | `custom_exec_no_verify_4ee8.bin` is **not in the current working directory** — the exploit is silently skipped. Put it next to where you run `spd_dump`, or `cd` there |
| file created somewhere else / “file not found” after `read_part … /abs/path/file` | `spd_dump` writes under the **basename in its cwd** (`get_fix_fn`). Use `path <dir>` or move the file afterwards |
| output looks truncated when reading `trustos_a`/`sml_a` | `spd_dump` trims ("chsize") BSP images to their real size — that is the complete image |
| `wof part offset file` hangs / times out on `super` | `wof` dumps the **whole partition** first (5.6 GB for `super`). Use `w part file` from offset 0 instead (writes exactly the file length) |
| `unexpected response (0x00fe)` right after the FDL upload | harmless message from the FDL ("incompatible partition") — continue |
| `Write Part Done: w_force ...` on a different partition name than expected | `w`/`w_force` on A/B devices automatically picks `_a`/`_b`; the message shows the internal name, the write is correct |
| writing `vbmeta` via FDL2 ends in a loop | on Unisoc some headers require the DHTB header at 0xffe00; avoid writing vbmeta except through `verity 0/1` |

## AVB / boot

| Symptom | Cause |
|---|---|
| logo loop, no ADB, after `verity 0` on a **locked** device | libavb aborts before generating the `androidboot.*` command line because the modified vbmeta is not signed. Unlock the bootloader first |
| `androidboot.veritymode=disabled` and still no boot | check the remaining `androidboot.*` lines in `uboot_log`; an empty command line means the vbmeta signature check failed |
| boot loop after flashing a GSI on the locked device with unchanged vbmeta | dm-verity mismatch on `system` (hashtree in `vbmeta_system_a`) |
| `sys.boot_completed` never 1, but `adb` is present | look at `adb logcat -b all -d` or `dmesg`; on the GSI the common cause is a missing vendor driver or a wrong GSI arch (must be `arm64`, not `a64` — this device is 64-bit user space) |

## Diagnostics that always help

```
# Bootloader log (ring buffer, 4 MB) — the most useful single file
spd_dump … exec read_part uboot_log 0 4194304 uboot_log.bin reset
strings -n 3 uboot_log.bin | grep -iE "avb|cmdline|veritymode|abnormal|boot_reason|ANDROID"

# Unlock state
spd_dump … exec read_part miscdata 8192 64 m.bin reset
xxd m.bin

# Partition table
spd_dump … exec partition_list parts.xml
```

## Tools and their quirks (for reference)

* `gen_spl-unlock` patches `spl-unlock.bin`; the input file is only trimmed.
* `spd_dump` `r <name>` writes the file **without extension** (`splloader`, `uboot`);
  the `read_part` path uses the name you pass (basename only, see above).
* `verity 0` = write byte `0x01` at offset 0x7B of `vbmeta` (flags = HASHTREE_DISABLED),
  `verity 1` = write `0x00` to all six vbmeta partitions.
* `w super file` writes `len(file)` bytes from offset 0, no erase. A 4 MB head file is
  enough to change metadata; a 670 MB file restores the stock system.
