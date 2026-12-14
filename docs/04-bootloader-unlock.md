# 04 — BootROM access and bootloader unlock

This is the step that makes everything else possible. It is derived from
`unlock_autopatch_9863a.bat` in the TomKing062 release package
(`sc9863a_Itel_Vision_3.zip`), ported to Linux. The same sequence is reported working on
another SC9863A device (Haier M53, issue #260).

> **Read first.** Between step 3 and step 7 the `splloader` partition is erased. If the
> process stops there, the device stays in BootROM (visible as `1782:4d00`, `bcdDevice
> 2.02`) and can be recovered with `spd_dump` — keep `splloader`, `uboot`,
> `u-boot-spl-16k-sign.bin`, `uboot_bak.bin` and the FDL files. Unlocking wipes all user
> data.

## 0. Preparing the tooling

```bash
git clone https://github.com/TomKing062/spreadtrum_flash.git
cd spreadtrum_flash && make            # needs libusb-1.0-0-dev, libxml2-dev
# -> ./spd_dump

# exploit package (release 1.72, asset sc9863a_Itel_Vision_3.zip):
#   fdl1-dl.bin  fdl2-dl.bin  fdl2-cboot.bin  misc-wipe.bin
#   custom_exec_no_verify_4ee8.bin  gen_spl-unlock.exe  chsize.exe  unlock_autopatch_9863a.bat
```

Compile the two small helpers from the `info` branch of
`CVE-2022-38694_unlock_bootloader`:

```bash
curl -LO https://raw.githubusercontent.com/TomKing062/CVE-2022-38694_unlock_bootloader/info/gen_spl-unlock.c
curl -LO https://raw.githubusercontent.com/TomKing062/CVE-2022-38694_unlock_bootloader/info/chsize.c
gcc -O2 -o gen_spl-unlock gen_spl-unlock.c
gcc -O2 -o chsize chsize.c
```

> **Important:** `spd_dump` loads `custom_exec_no_verify_4ee8.bin` **from its current
> working directory**. If the file is missing, `exec_addr` is silently skipped, FDL1
> fails its signature check and you see `CHECK_BAUD FAIL` / `wrong command or wrong
> mode detected`. Always run `spd_dump` in a directory that contains that file.

## 1. Getting into download mode

1. Tablet is off (hold **Power** 10 s if needed).
2. Hold **Volume Down**, plug USB into the PC, keep holding ~10 s.

Check `dmesg` / `lsusb`. You need `1782:4d00` with **`bcdDevice 2.02`** and *no*
manufacturer/product strings. `bcdDevice 24.16` with `Product: Gadget Serial` is the
U-Boot gadget — commands will time out; power-cycle and repeat.

All `spd_dump` invocations below use the same prelude:

```
spd_dump --wait 300 --verbose 1 \
  exec_addr 0x4ee8 \
  fdl fdl1-dl.bin 0x5000 \
  fdl fdl2-dl.bin 0x9efffe00 \
  exec …
```

(`exec_addr 0x4ee8` is the CVE-2022-38694 shellcode for SC9863A; 0x5000 is the FDL1 load
address, 0x9efffe00 the FDL2 address.)

## 2. Dump and erase SPL / U-Boot

```
spd_dump … exec r splloader r uboot e splloader e splloader_bak reset
```

`spd_dump` writes `splloader` (56,852 bytes) and `uboot` (889,636 bytes) into its working
directory, then erases both `splloader` and `splloader_bak`. **Copy both files somewhere
safe before going on.**

## 3. Patch and prepare the files (offline, no device)

```bash
./gen_spl-unlock splloader        # prints a size, creates spl-unlock.bin
raw=$(./chsize splloader)         # trims to image size; rename the result
mv splloader u-boot-spl-16k-sign.bin
./chsize uboot
mv uboot uboot_bak.bin
```

What `gen_spl-unlock` does (from its source): it checks the Sprd image header
(`0x42544844` "DHTB"), trims to the real image size and patches 4 instructions
(`0x34000060` pattern) with NOPs (`0xD503201F`) — this removes the signature check from
the SPL — and writes the result to **`spl-unlock.bin`**. The input file stays unpatched
(only trimmed), which is why it becomes the restore file `u-boot-spl-16k-sign.bin`.

## 4. Erase again, then put the cboot FDL2 into `uboot`

```
spd_dump … exec e splloader e splloader_bak reset
```

Power-cycle and enter download mode again (as in step 1), then:

```
spd_dump … exec w uboot fdl2-cboot.bin reset
```

Wait about 10 seconds.

## 5. Run the unlock SPL

```
spd_dump --wait 300 --verbose 1 exec_addr 0x4ee8 fdl spl-unlock.bin 0x5000
```

Note: no `fdl2` and no `exec` — this only loads the patched SPL at 0x5000 and lets it
run. The tool prints `EXEC FDL1` followed by `connection closed`; that is expected.
Sometimes the step has to be run twice.

## 6. Check the unlock state

```
spd_dump … exec verbose 2 read_part miscdata 8192 64 m.bin reset
```

* `m.bin` = 64 zero bytes → still **locked**
* `m.bin` = 32 bytes + 16-byte hash + identical 16-byte hash → **unlocked**

On the tested device, the stock `miscdata` at offset 8192 is 64 zeros; after the unlock
it became:

```
f149f319fab5a16def595c7d04502b69 e025f141bb85efe910e8901e76155164  2f2a9778e984cf1a064d4cadec4da713
                                  2f2a9778e984cf1a064d4cadec4da713
```

## 7. Restore SPL, U-Boot and wipe the state

```
spd_dump … exec skip_confirm 1 \
  w splloader u-boot-spl-16k-sign.bin \
  w uboot uboot_bak.bin \
  w misc misc-wipe.bin \
  reset
```

The device wipes user data ("erasing…"), reboots showing

> `boot logo: lock flag is unlocked, skip verify`

and afterwards reports:

```
ro.boot.verifiedbootstate = orange
ro.boot.flash.locked     = 0
ro.boot.vbmeta.device_state = unlocked
```

From here on, `verity 0` and a modified `vbmeta` are accepted (see next step in
[06-install-gsi.md](06-install-gsi.md)).

## What could go wrong

| Symptom | Cause | Fix |
|---|---|---|
| `CHECK_BAUD FAIL` / `wrong command or wrong mode` | shellcode file not in cwd, or `bcdDevice 24.16` (U-Boot gadget, not BootROM) | put `custom_exec_no_verify_4ee8.bin` into cwd, power-cycle, re-enter BootROM |
| `LIBUSB_ERROR_TIMEOUT` everywhere | BootROM idle for >2 min, or `LIBUSB_ERROR_BUSY` because another `spd_dump` is running | replug; check `pgrep spd_dump` |
| Device still locked after step 5 | unlock SPL must run with the cboot FDL2 in `uboot` and the *erased* SPL; may need a second run | repeat steps 4–6 |
| Device shows the logo and reboots | battery too low | charge, retry |
| After step 7 nothing happens | wait a few minutes: user data is being erased | let it finish |
