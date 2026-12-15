#!/usr/bin/env python3
"""Wait for a fresh Unisoc BootROM and write a super image with spd_dump.

The BROM (`1782:4d00`, bcdDevice 0202) only stays visible briefly after the key
combination (power off, hold volume-down, plug USB). This watcher arms when the device
is absent and fires on the next fresh 0202 appearance. After the write it reads back one
metadata slot (65,536 bytes at 12,288 of `super`) and compares its md5 with a file.

Usage:
  write_super_watcher.py --spd-dump ./spd_dump --image super_new23.img \
      --expect super_meta_new23_pad.bin [--timeout 2400]

Requires `custom_exec_no_verify_4ee8.bin` in the spd_dump directory (cwd).
"""
import argparse
import glob
import hashlib
import os
import subprocess
import time


def dev():
    for d in glob.glob("/sys/bus/usb/devices/*/"):
        try:
            if open(d + "idVendor").read().strip() != "1782":
                continue
            if open(d + "idProduct").read().strip() != "4d00":
                continue
            return open(d + "bcdDevice").read().strip()
        except OSError:
            continue
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spd-dump", required=True)
    ap.add_argument("--image", required=True)
    ap.add_argument("--expect", required=True,
                    help="65,536-byte metadata slot file to compare with")
    ap.add_argument("--fdl1", default="fdl1-dl.bin")
    ap.add_argument("--fdl2", default="fdl2-dl.bin")
    ap.add_argument("--timeout", type=int, default=2400)
    a = ap.parse_args()

    work = os.path.dirname(os.path.abspath(a.spd_dump))
    img = os.path.abspath(a.image)
    check = os.path.join(work, "check_after_write.bin")
    expect_md5 = hashlib.md5(open(a.expect, "rb").read()).hexdigest()

    armed = False
    t0 = time.time()
    while time.time() - t0 < a.timeout:
        d = dev()
        if d is None:
            armed = True
            time.sleep(0.15)
            continue
        if d != "0202" or not armed:
            time.sleep(0.15)
            continue
        armed = False
        time.sleep(2)
        print(time.strftime("%H:%M:%S"), "BROM present -> writing", img, flush=True)
        cmds = ["sudo", "-n", a.spd_dump, "--wait", "3", "--verbose", "1",
                "exec_addr", "0x4ee8",
                "fdl", a.fdl1, "0x5000",
                "fdl", a.fdl2, "0x9efffe00",
                "exec", "blk_size", "65535", "skip_confirm", "1",
                "w", "super", img,
                "read_part", "super", "12288", "65536", os.path.basename(check),
                "reset"]
        try:
            pr = subprocess.run(cmds, cwd=work, capture_output=True, text=True, timeout=1500)
            out = pr.stdout + pr.stderr
        except subprocess.TimeoutExpired:
            out = "TIMEOUT"
        for line in out.splitlines():
            if any(k in line for k in ("Write Part", "Read Part", "failed", "Done", "wrote")):
                print("   ", line.strip()[:140], flush=True)
        if "Write Part Done: super" in out and os.path.exists(check):
            got = hashlib.md5(open(check, "rb").read()).hexdigest()
            print("read back:", got, "expected:", expect_md5,
                  "OK" if got == expect_md5 else "MISMATCH", flush=True)
            return 0 if got == expect_md5 else 1
        print("attempt failed - waiting for next fresh BROM", flush=True)
    print("timeout", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
