#!/usr/bin/env python3
"""Split a GSI image at the size of the first system_a extent.

Usage:  split_gsi.py gsi.img [boundary=669351936] [outdir=.]
        -> gsi_part0  (first boundary bytes, goes to super + 1,048,576)
        -> gsi_rest   (rest, goes to super + 3,008,364,544)
"""
import sys, os


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    src = sys.argv[1]
    boundary = int(sys.argv[2]) if len(sys.argv) > 2 else 669351936
    outdir = sys.argv[3] if len(sys.argv) > 3 else "."
    size = os.path.getsize(src)
    if size <= boundary:
        print("ERROR: GSI (%d) is not larger than the first extent (%d)" % (size, boundary))
        return 1
    with open(src, "rb") as fi, \
         open(os.path.join(outdir, "gsi_part0"), "wb") as f0, \
         open(os.path.join(outdir, "gsi_rest"), "wb") as f1:
        left = boundary
        while left:
            chunk = fi.read(min(64 * 1024 * 1024, left))
            if not chunk: break
            f0.write(chunk); left -= len(chunk)
        while True:
            chunk = fi.read(64 * 1024 * 1024)
            if not chunk: break
            f1.write(chunk)
    print("gsi_part0:", os.path.getsize(os.path.join(outdir, "gsi_part0")))
    print("gsi_rest :", os.path.getsize(os.path.join(outdir, "gsi_rest")))
    print("sum      :", os.path.getsize(os.path.join(outdir, "gsi_part0")) + os.path.getsize(os.path.join(outdir, "gsi_rest")), "(image:", size, ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
