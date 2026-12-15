#!/usr/bin/env python3
"""Compose a new full `super` image for a GSI update.

Takes an existing, working full super image (e.g. from a previous GSI install), writes a
new 4 MB head (metadata with extended system_a) over the start and fills the system_a
extents with the slices of a new GSI image. Everything else (vendor, product,
system_ext, vendor_dlkm) stays untouched.

Usage:
  compose_super_update.py --src super_new.img --out super_new23.img \
      --head super_head_new23.bin --gsi gsi.img

The extents are read from the metadata in --head.
"""
import argparse
import hashlib
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lp_extents import parse_slot, SLOT0  # noqa: E402

BUF = 8 * 1024 * 1024


def md5_range(fh, off, ln):
    h = hashlib.md5()
    fh.seek(off)
    left = ln
    while left > 0:
        b = fh.read(min(BUF, left))
        if not b:
            break
        h.update(b)
        left -= len(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--gsi", required=True)
    a = ap.parse_args()

    head = open(a.head, "rb").read()
    m = parse_slot(head, SLOT0)
    sysp = [p for p in m["parts"]
            if p["name"].split(b"\x00")[0] == b"system_a"][0]
    exts = [(m["exts"][sysp["fext"] + j][2] * 512, m["exts"][sysp["fext"] + j][0] * 512)
            for j in range(sysp["next"])]
    cap = sum(ln for _, ln in exts)
    gsi_size = os.path.getsize(a.gsi)
    print("system_a extents:", exts, "capacity", cap, "gsi", gsi_size)
    if gsi_size > cap:
        raise SystemExit("GSI does not fit (build a bigger metadata first)")

    shutil.copyfile(a.src, a.out)
    with open(a.out, "r+b") as f, open(a.gsi, "rb") as g:
        f.seek(0)
        f.write(head)
        pos = 0
        for i, (off, ln) in enumerate(exts):
            take = min(ln, gsi_size - pos)
            f.seek(off)
            left = take
            g.seek(pos)
            while left > 0:
                b = g.read(min(BUF, left))
                if not b:
                    raise SystemExit("gsi short read")
                f.write(b)
                left -= len(b)
            print("extent %d @%d: wrote %d bytes (gsi %d..%d)" % (i, off, take, pos, pos + take))
            pos += take
    print("done:", a.out, os.path.getsize(a.out))


if __name__ == "__main__":
    main()
