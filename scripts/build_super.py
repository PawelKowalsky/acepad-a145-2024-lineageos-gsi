#!/usr/bin/env python3
"""Assemble a full super image: dumped used area + GSI in the two system_a extents.

Usage:  build_super.py --chunks superdump --gsi gsi.img --out super_new.img

Constants are those of the Acepad A145-2024 layout documented in docs/02:
  used area   0 .. 3,008,364,544 (chunks dumped with dump_super.py)
  extent 0    669,351,936 bytes at   1,048,576
  extent 1    rest of the GSI at 3,008,364,544
"""
import argparse, glob, os

TOTAL = 5872025600
SYS_OFF = 1048576
EXT0 = 669351936
REST_OFF = 3008364544


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunks", required=True)
    ap.add_argument("--gsi", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.chunks, "chunk_*.bin")))
    if not files:
        print("no chunks in", a.chunks); return 1
    gsize = os.path.getsize(a.gsi)
    with open(a.out, "wb") as fo:
        fo.truncate(TOTAL)
        pos = 0
        for f in files:
            with open(f, "rb") as fi:
                while True:
                    b = fi.read(64 * 1024 * 1024)
                    if not b: break
                    fo.seek(pos); fo.write(b); pos += len(b)
        print("used area:", pos)
        with open(a.gsi, "rb") as g:
            fo.seek(SYS_OFF)
            left = EXT0
            while left:
                b = g.read(min(64 * 1024 * 1024, left))
                if not b: break
                fo.write(b); left -= len(b)
            fo.seek(REST_OFF)
            while True:
                b = g.read(64 * 1024 * 1024)
                if not b: break
                fo.write(b)
    print("wrote", a.out, os.path.getsize(a.out), "from GSI", gsize)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
