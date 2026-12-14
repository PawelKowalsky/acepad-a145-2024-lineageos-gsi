# 01 — Device overview

## Hardware

| Item | Value |
|---|---|
| Marketing name | Acepad A145-2024 |
| SoC | Unisoc SC9863A (4x Cortex-A55 @1.6 GHz + 4x @1.2 GHz, PowerVR GE8322) |
| RAM | 4 GB (some A145-2024 units are sold as 8/128) |
| Storage | 128 GB eMMC (`userdata` 112,839 MB) |
| Display | 10.1", 1200x1920 |
| Battery | 5,500 mAh |
| USB | `1782:4d00` in download/BootROM mode, `1782:4003` Android gadget, `18d1:4ee0` fastboot |

Internal board names found in the firmware: `m107_9863a_64_s` (used in the fstab
file name), `s9863a1h10`, `s9863a1h10_go`, `s9863a1h10_go_32b` (fstab variants shipped
in `vendor_boot`). The device reports `ro.board.platform=sp9863a` and
`ro.hardware=m107_9863a_64_s`.

## Stock software

| Property | Value |
|---|---|
| Android | 12 (API 31, VNDK 31) |
| Build | `SD100009` (`ro.build.version.incremental`) |
| Fingerprint | `Acepad/A145/A145:12/SP1A.210812.016/SD100003:user/release-keys` |
| Security patch | 2022-10-05 |
| Build date | Wed Jun 14 2023 |
| Kernel | 5.4.161 (`5.4.161-android12-9-g765976330ae9-dirty`), built 2023-06-14 |
| Userspace | 64-bit (`ro.zygote=zygote64_32`, `arm64-v8a`) |
| A/B | yes, **Virtual A/B** (`header flags: virtual_ab_device`), slot `_a` only |

There is **no official firmware download**. acepad.de offers manuals (A13, A14, A15)
and declarations of conformity only. A 4PDA thread for the `m107` family warns that
the same model name is sold with different panels / touch controllers / cameras and
that flashing a foreign scatter configuration bricks the device or leaves it with a
wrong panel. That is why this guide **only replaces `system`** (inside `super`) and
never touches `vendor`, `boot`, `vendor_boot`, `dtbo` or `product`.

## Boot modes

| Mode | How | USB ID | Notes |
|---|---|---|---|
| Android | normal power-on | `18d1:4ee8` | ADB works if USB debugging was enabled before |
| U-Boot fastboot | `adb reboot bootloader` (or key combo) | `18d1:4ee0` | `flashing unlock` → `unknown cmd.`; `oem get_identifier_token` returns only the serial in hex; flashing is unreliable (`partition size: 0`) — all writes in this guide go through `spd_dump`/BootROM |
| **BootROM (download)** | power off, hold **Volume Down**, plug USB, keep holding ~10 s | `1782:4d00` with **`bcdDevice 2.02`** and *empty* strings | the mode `spd_dump` needs |
| Secondary bootloader gadget | device is booting / stuck | `1782:4d00` with `bcdDevice 24.16`, `Product: Gadget Serial`, `Manufacturer: spreadtrum with musb-hdrc` | **not** the BootROM — commands time out |

Two practical notes:

* The BootROM only accepts commands for about **two minutes** after it connects. After
  that the device is still visible on USB but every transfer times out
  (`LIBUSB_ERROR_TIMEOUT`). Plan each session to take under two minutes, or re-plug.
* A battery below ~10 % makes the device fall into a logo boot loop (the tablet looks
  "dead"). Charge it before any flashing session.

## Security levels after installing the GSI

| Layer | Version | Note |
|---|---|---|
| System (GSI) | security patch **2026-11-01** | LineageOS 21.0-20261109 |
| Vendor | 2022-10-05 | old stock vendor; unchanged by a GSI |
| Kernel | 5.4.161, built 2023-06-14 | stock `boot_a`, unchanged |
| Verified boot | `orange` (unlocked) | the bootloader warns at every boot |
| Build type | `userdebug`, AOSP test keys | Play Integrity will fail |

A GSI can only update `system`. Vendor firmware, kernel and the vendor HALs remain
at the 2022/2023 level. That is fine for media playback, browsing and offline use, but
this device should not be used for sensitive logins or banking.
