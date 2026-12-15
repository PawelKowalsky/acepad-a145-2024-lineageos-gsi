# LineageOS (Android 14 → 16) on the Acepad A145-2024

A complete, tested procedure to replace the stock Android 12 with a **LineageOS GSI
(arm64)** on the **Acepad A145-2024** tablet (Unisoc SC9863A).

The device ships with a locked bootloader and no official firmware downloads.
This guide shows how the bootloader is unlocked with the Unisoc BootROM exploit
(CVE-2022-38694), how the dynamic `super` partition is resized, and how the GSI is
flashed and booted. Every command in `docs/` was executed on real hardware.

> **Result:** unlocked bootloader, `verity 0`.
> LineageOS 21 (Android 14) booted first (`21.0-20261109`, patch 2026-11-01);
> then **LineageOS 23.2 (Android 16 QPR2)** — vanilla (`23.2-20260524-VANILLA-EXT4-GSI`,
> [docs/09](docs/09-upgrade-lineageos-23.md)) and finally **with GApps**
> (`23.2-20260524-GAPPS-EXT4-GSI`, Play Store + Play services, 6 extents,
> [docs/10](docs/10-lineageos-23-gapps.md)). `sys.boot_completed=1`.
>
> **Firmware download:** the finished `super_new23g.img` (split into <2 GiB parts) and
> the signed stock boot are attached to the
> [release](https://github.com/PawelKowalsky/acepad-a145-2024-lineageos-gsi/releases/tag/v1.0-lineageos-23.2-gapps) —
> instructions in [docs/13](docs/13-download-firmware.md).
> Android 17 (LineageOS 24.0) does **not** boot on this vendor (two builds tested):
> [docs/11](docs/11-android-17-attempts.md). Root (Magisk) was attempted and is still
> open: [docs/12](docs/12-root-and-avb-signing.md).

---

## Device facts

| | |
|---|---|
| Model | Acepad A145-2024 |
| SoC | Unisoc SC9863A (8x Cortex-A55, PowerVR GE8322) |
| Board | `m107_9863a_64_s` (`ro.board.platform=sp9863a`) |
| RAM / storage | 4 GB / 128 GB (other variants exist) |
| Display | 10.1", 1200x1920 |
| Stock Android | 12 (SDK 31), build `SD100009`, patch 2022-10-05 |
| Userspace | 64-bit (`ro.zygote=zygote64_32`, `arm64-v8a`) |
| Kernel | 5.4.161, built 2023-06-14 |
| Slots | A/B with **Virtual A/B**; only slot A has extents (slot B is empty) |
| Bootloader | locked by default; U-Boot fastboot exists but `flashing unlock` is `unknown cmd.` |

---

## Read this first (disclaimer)

* **There is no stock firmware for this device.** Acepad only publishes manuals and
  declarations of conformity. The partition dumps you make in step 2 are your only
  way back. Do them and keep them somewhere safe.
* Unlocking the bootloader **wipes all user data** and shows the "bootloader unlocked"
  warning at every boot.
* After unlocking, **Play Integrity / SafetyNet fails** (the bootloader stays unlocked).
  The vanilla GSI comes without Google apps; the GAPPS build in
  [docs/10](docs/10-lineageos-23-gapps.md) includes Play Store and Play services.
  Root is not available yet ([docs/12](docs/12-root-and-avb-signing.md)).
* The system security patch level follows the GSI build (LineageOS 21 build 20261109 →
  patch 2026-11-01; LineageOS 23.2 build 20260524 → patch 2026-05-01 — check the build
  date, a newer Android version is not always a newer patch). The **vendor partition
  (stock Android 12, 2022-10-05) and kernel (5.4.161, Jun 2023) stay at the old stock
  level** — a GSI can only replace `system`, and no newer vendor/kernel exists.
  See [docs/09](docs/09-upgrade-lineageos-23.md#security-status-december-2026).
* These steps were verified on one device. Different white-label tablets on the same
  SoC can share the model name with different panels/touch controllers. Flashing a
  foreign `super` would hit those differences; this guide deliberately keeps
  `vendor`, `boot`, `vendor_boot` and `product` untouched.

---

## Requirements

* A Linux PC with `libusb-1.0-0-dev`, `gcc`, `git`, `python3`, `lz4` and `erofs-utils`
* A working USB data cable (short, good contact — this matters more than you think)
* Tablet charged to at least ~40 %
* The tooling from [TomKing062/CVE-2022-38694_unlock_bootloader](https://github.com/TomKing062/CVE-2022-38694_unlock_bootloader)
  (release 1.72 → **`sc9863a_Itel_Vision_3.zip`**) and
  [TomKing062/spreadtrum_flash](https://github.com/TomKing062/spreadtrum_flash)
* A LineageOS GSI for arm64 A/B: `lineage-21.0-……-UNOFFICIAL-arm64_bvN.img.gz`
  (tested with build 20261109 from the Andy Yan GSI project)

---

## The procedure in six phases

| Phase | What | Document |
|---|---|---|
| 1 | BootROM access with the CVE-2022-38694 exploit (`spd_dump`) | [docs/04](docs/04-bootloader-unlock.md) |
| 2 | Dump every partition — your only backup | [docs/07](docs/07-restore-stock.md) |
| 3 | Extend `super` metadata: `system_a` 638 MB → 2.43 GB (2 extents) | [docs/05](docs/05-super-metadata.md) |
| 4 | **Unlock the bootloader** (`gen_spl-unlock`, `spl-unlock.bin`, `misc-wipe`) | [docs/04](docs/04-bootloader-unlock.md) |
| 5 | Build `super_new.img` (GSI in the two extents) and write it | [docs/06](docs/06-install-gsi.md) |
| 6 | `verity 0` → reboot → LineageOS 21 | [docs/06](docs/06-install-gsi.md) |
| 7 | Upgrade to **LineageOS 23.2 (Android 16)**: a third extent for `system_a`, new `super` image, flash, **userdata wipe** | [docs/09](docs/09-upgrade-lineageos-23.md) |
| 8 | **GApps** variant of 23.2: `system_a` grows to **six extents**; flash; the finished image is in the release | [docs/10](docs/10-lineageos-23-gapps.md) · [docs/13](docs/13-download-firmware.md) |
| — | Android 17 (LineageOS 24.0) tested — does not boot on this vendor (control test: metadata/4 extents are fine) | [docs/11](docs/11-android-17-attempts.md) |
| — | Root attempts (Magisk v31.1 / v28.1 / v26.4), AVB signing with the TomKing062 test keys, 64 MiB footer pitfall | [docs/12](docs/12-root-and-avb-signing.md) |

Background, analysis and exact numbers:

* [docs/01-device-overview.md](docs/01-device-overview.md) — device, stock software, security levels
* [docs/02-partition-layout.md](docs/02-partition-layout.md) — partition table and `super` extents
* [docs/03-avb-analysis.md](docs/03-avb-analysis.md) — AVB chain, keys, why a locked device refuses the GSI
* [docs/08-troubleshooting.md](docs/08-troubleshooting.md) — every pitfall we hit, with the symptom
* [docs/09-upgrade-lineageos-23.md](docs/09-upgrade-lineageos-23.md) — Android 16 upgrade, security status and limits (vendor/kernel frozen at 2022/2023), newer GSI options
* [docs/10-lineageos-23-gapps.md](docs/10-lineageos-23-gapps.md) — GApps build, six extents, post-install settings
* [docs/11-android-17-attempts.md](docs/11-android-17-attempts.md) — Android 17 / LineageOS 24.0: two builds, control test, BCB wipe
* [docs/12-root-and-avb-signing.md](docs/12-root-and-avb-signing.md) — Magisk attempts, AVB header facts, `avbtool` re-sign recipe, `uboot_log`
* [docs/13-download-firmware.md](docs/13-download-firmware.md) — release assets, reassembly, checksums, flash recipe

---

## Repository layout

```
docs/         step-by-step guides and technical analysis (English)
scripts/      helper scripts used in the guide (Python 3, stdlib only)
artifacts/    measured data from the tested device: partition table, fstab,
              the validated extended metadata blob, AVB info
```

## Quick summary of the unlock sequence

(For reference only — read [docs/04-bootloader-unlock.md](docs/04-bootloader-unlock.md) first.)

```
1. spd_dump … exec r splloader r uboot e splloader e splloader_bak reset
2. gen_spl-unlock splloader          # creates spl-unlock.bin (4 instructions patched)
   chsize splloader; chsize uboot    # rename to u-boot-spl-16k-sign.bin / uboot_bak.bin
3. spd_dump … exec e splloader e splloader_bak
4. spd_dump … exec w uboot fdl2-cboot.bin reset
5. spd_dump exec_addr 0x4ee8 fdl spl-unlock.bin 0x5000
6. spd_dump … exec read_part miscdata 8192 64 m.bin   # 64 zero bytes = locked, else unlocked
7. spd_dump … exec w splloader u-boot-spl-16k-sign.bin w uboot uboot_bak.bin w misc misc-wipe.bin reset
```

Then:

```
spd_dump … exec w super super_new.img verity 0 reset
```

---

## Credits

* **TomKing062** — [CVE-2022-38694_unlock_bootloader](https://github.com/TomKing062/CVE-2022-38694_unlock_bootloader)
  and [spreadtrum_flash](https://github.com/TomKing062/spreadtrum_flash) (the `spd_dump` fork with
  `exec_addr`, `dis_avb`, `verity`, `wof` …) and the wiki pages
* **NCC Group** — the original Unisoc BootROM vulnerability research (CVE-2022-38694)
* **phhusson / TrebleDroid**, **Andy Yan** — GSI builds and documentation
* **ravindu644** — static Android `lptools` binaries (lpdump/lpunpack)
* Issue reporters in the TomKing062 repos, especially #260 (Haier M53), #78 (ZTE Blade A51),
  #364 (BLU M8L), and phhusson/treble_experimentations #1602/#2614 — their reports showed
  that unlocking is the step that makes a modified `vbmeta` acceptable on SC9863A.

## License

* Text and documentation: CC BY-SA 4.0
* Scripts: MIT
