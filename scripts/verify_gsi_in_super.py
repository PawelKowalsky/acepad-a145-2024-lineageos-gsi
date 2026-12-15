#!/usr/bin/env python3
"""Verify a composed super image against its head and the GSI image it contains.

What is checked:
  1. md5(first 1 MB of super) == md5(first 1 MB of head)      (metadata zone intact)
  2. md5(extent0 + extent1 + … concatenated) == md5(gsi)      (the logical system_a image)
  3. ext4 magic 0xef53 at extent0 + 1080

Usage:  verify_gsi_in_super.py super_new23.img super_head_new23.bin gsi.img
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lp_extents import parse_slot, SLOT0  # noqa: E402

BUF = 8 * 1024 * 1024


def md5_file_range(path, off, ln):
    h = hashlib.md5()
    with open(path, "rb") as f:
        f.seek(off)
        left = ln
        while left > 0:
            b = f.read(min(BUF, left))
            if not b:
                break
            h.update(b)
            left -= len(b)
    return h.hexdigest()


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    sup, head, gsi = sys.argv[1:4]
    hb = open(head, "rb").read()
    m = parse_slot(hb, SLOT0)
    sysp = [p for p in m["parts"]
            if p["name"].split(b"\x00")[0] == b"system_a"][0]
    exts = [(m["exts"][sysp["fext"] + j][2] * 512, m["exts"][sysp["fext"] + j][0] * 512)
            for j in range(sysp["next"])]

    ok = True
    a, b = md5_file_range(sup, 0, 1048576), md5_file_range(head, 0, 1048576)
    print("meta zone md5:", a, "head:", b, "MATCH" if a == b else "MISMATCH")
    ok &= a == b

    with open(sup, "rb") as f:
        f.seek(exts[0][0] + 1080)
        magic = f.read(2)
    print("ext4 magic at extent0+1080:", magic.hex(), "OK" if magic == b"\x53\xef" else "BAD")
    ok &= magic == b"\x53\xef"

    h = hashlib.md5()
    with open(sup, "rb") as f:
        for off, ln in exts:
            f.seek(off)
            left = ln
            while left > 0:
                x = f.read(min(BUF, left))
                if not x:
                    raise SystemExit("short read")
                h.update(x)
                left -= len(x)
    g = md5_file_range(gsi, 0, os.path.getsize(gsi))
    print("logical system_a md5:", h.hexdigest())
    print("expected GSI md5:     ", g)
    ok &= h.hexdigest() == g
    print("RESULT:", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
